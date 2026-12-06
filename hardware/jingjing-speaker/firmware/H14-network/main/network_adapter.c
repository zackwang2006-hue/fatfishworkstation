#include "network_adapter.h"
#include "network_core.h"
#include "network_test_config.h"
#include "board_pins.h"
#include <stdio.h>
#include <string.h>
#include <strings.h>
#include <inttypes.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/gpio.h"
#include "esp_http_client.h"
#include "esp_event.h"
#include "esp_netif.h"
#include "esp_log.h"
#include "esp_timer.h"

static const char *TAG="H14_NET";
static h14_network_t network;
static portMUX_TYPE guard=portMUX_INITIALIZER_UNLOCKED;
static uint32_t (*privacy_reader)(void);
static void (*revoke_callback)(uint32_t,uint32_t);
static uint32_t privacy_epoch,cancel_session,cancel_generation;
static bool enabled,link_ready,cancel_pending,worker_busy,events_registered;
typedef struct {uint8_t bytes[H14_RECEIPT_BYTES];size_t count;bool overflow,content_type;} receipt_t;
/* Only network_worker owns the handle. Same capture reuses TLS; a new
 * session/generation, failure, end or cancel always destroys the old handle. */
static esp_http_client_handle_t worker_client;
static uint32_t client_session,client_generation,client_token;
static receipt_t worker_response;
static void close_client(void){
 if(worker_client){esp_http_client_cleanup(worker_client);worker_client=NULL;}
 client_session=client_generation=client_token=0;memset(&worker_response,0,sizeof(worker_response));
}

static bool config_valid(void){
 return h14_test_config.enabled&&strncmp(h14_test_config.origin,"https://",8)==0&&
        strlen(h14_test_config.origin)<200&&!strchr(h14_test_config.origin+8,'/')&&!strchr(h14_test_config.origin,'@')&&
        !strchr(h14_test_config.origin,'?')&&!strchr(h14_test_config.origin,'#')&&
        strlen(h14_test_config.ca_pem)>0&&strlen(h14_test_config.client_cert_pem)>0&&strlen(h14_test_config.client_key_pem)>0;
}
static bool privacy_valid(void){return gpio_get_level(PIN_MIC_RUN)&&privacy_reader&&privacy_reader()==privacy_epoch;}
static void revoke_locked(void){
 if(network.state==H14_NET_ACTIVE||network.state==H14_NET_COMPLETE){
  cancel_session=network.session;cancel_generation=network.generation;cancel_pending=true;
 }
 h14_network_revoke(&network);
}
void h14_net_revoke(uint32_t session,uint32_t generation){
 portENTER_CRITICAL(&guard);
 if(network.session==session&&network.generation==generation&&(network.state==H14_NET_ACTIVE||network.state==H14_NET_COMPLETE))revoke_locked();
 portEXIT_CRITICAL(&guard);
}
void h14_net_link_changed(bool ready){
 uint32_t s=0,g=0;
 portENTER_CRITICAL(&guard);link_ready=ready;
 if(!ready&&(network.state==H14_NET_ACTIVE||network.state==H14_NET_COMPLETE)){s=network.session;g=network.generation;revoke_locked();}
 portEXIT_CRITICAL(&guard);
 if(s&&revoke_callback)revoke_callback(s,g);
}
static void ip_event(void *arg,esp_event_base_t base,int32_t id,void *data){
 (void)arg;(void)base;(void)data;
 if(id==IP_EVENT_STA_GOT_IP)h14_net_link_changed(true);
 if(id==IP_EVENT_STA_LOST_IP)h14_net_link_changed(false);
}
esp_err_t h14_net_enable_test(void){
 if(!config_valid())return ESP_ERR_INVALID_STATE;
 if(!events_registered){
  esp_err_t e=esp_netif_init();if(e!=ESP_OK)return e;
  e=esp_event_loop_create_default();if(e!=ESP_OK&&e!=ESP_ERR_INVALID_STATE)return e;
  e=esp_event_handler_register(IP_EVENT,ESP_EVENT_ANY_ID,ip_event,NULL);if(e!=ESP_OK)return e;
  events_registered=true;
 }
 portENTER_CRITICAL(&guard);enabled=true;portEXIT_CRITICAL(&guard);
 ESP_LOGW(TAG,"Isolated test config armed; awaiting external network-ready IP event. No Wi-Fi connect or auto recording.");return ESP_OK;
}
bool h14_net_begin(uint32_t s,uint32_t g,uint32_t samples,uint32_t privacy){
 portENTER_CRITICAL(&guard);
 bool ok=enabled&&link_ready&&!cancel_pending&&!worker_busy&&gpio_get_level(PIN_MIC_RUN)&&privacy_reader&&privacy_reader()==privacy;
 if(ok){privacy_epoch=privacy;ok=h14_network_begin(&network,s,g,samples);}
 portEXIT_CRITICAL(&guard);return ok;
}
bool h14_net_enqueue(const uint8_t *wire,size_t length){
 h13_frame_ack_t id;bool tail;
 if(!h13_frame_decode_header(wire,length,&id,&tail))return false;
 portENTER_CRITICAL(&guard);
 if(network.state!=H14_NET_ACTIVE||network.session!=id.session||network.generation!=id.generation){portEXIT_CRITICAL(&guard);return false;}
 bool ok=enabled&&link_ready&&privacy_valid();
 if(ok)ok=h14_network_enqueue_frame(&network,wire,length);
 if(!ok){cancel_session=id.session;cancel_generation=id.generation;cancel_pending=true;h14_network_revoke(&network);}
 portEXIT_CRITICAL(&guard);return ok;
}
bool h14_net_end(uint32_t s,uint32_t g){
 portENTER_CRITICAL(&guard);
 if(network.state!=H14_NET_ACTIVE||network.session!=s||network.generation!=g){portEXIT_CRITICAL(&guard);return false;}
 bool ok=enabled&&link_ready&&privacy_valid()&&h14_network_end(&network,s,g);
 if(!ok){cancel_session=s;cancel_generation=g;cancel_pending=true;h14_network_revoke(&network);}
 portEXIT_CRITICAL(&guard);return ok;
}
static bool message_current(const h14_message_t *m){
 portENTER_CRITICAL(&guard);
 bool ok=enabled&&link_ready&&(m->kind==H14_CANCEL||(privacy_valid()&&h14_network_is_current(&network,m)));
 portEXIT_CRITICAL(&guard);return ok;
}
static esp_err_t http_event(esp_http_client_event_t *event){
 receipt_t *r=event->user_data;
 if(event->event_id==HTTP_EVENT_ON_HEADER&&event->header_key&&event->header_value&&strcasecmp(event->header_key,"Content-Type")==0)r->content_type=strcasecmp(event->header_value,"application/octet-stream")==0;
 if(event->event_id==HTTP_EVENT_ON_DATA){
  if(event->data_len<0||(size_t)event->data_len>sizeof(r->bytes)-r->count){r->overflow=true;return ESP_FAIL;}
  memcpy(r->bytes+r->count,event->data,(size_t)event->data_len);r->count+=(size_t)event->data_len;
 }
 return ESP_OK;
}
static bool send_message(const h14_message_t *m,uint8_t receipt[24]){
 static const char *paths[]={"","/device/session","/device/frame","/device/end","/device/cancel"};
 char url[256];receipt_t *response=&worker_response;
 if(m->kind<1||m->kind>4||!message_current(m)){close_client();return false;}
 int size=snprintf(url,sizeof(url),"%s%s",h14_test_config.origin,paths[m->kind]);if(size<0||(size_t)size>=sizeof(url)){close_client();return false;}
 bool matches=worker_client&&client_session==m->session&&client_generation==m->generation&&(m->kind==H14_CANCEL||client_token==m->token);
 if(m->kind==H14_SESSION||!matches)close_client();
 if(!worker_client){
  esp_http_client_config_t config={.url=url,.method=HTTP_METHOD_POST,.cert_pem=h14_test_config.ca_pem,
   .client_cert_pem=h14_test_config.client_cert_pem,.client_key_pem=h14_test_config.client_key_pem,
   .skip_cert_common_name_check=false,.tls_version=ESP_HTTP_CLIENT_TLS_VER_TLS_1_2,
   .timeout_ms=1000,.disable_auto_redirect=true,.max_authorization_retries=-1,.is_async=true,.keep_alive_enable=true,
   .event_handler=http_event,.user_data=response,.buffer_size=512,.buffer_size_tx=1024};
  worker_client=esp_http_client_init(&config);if(!worker_client)return false;
  client_session=m->session;client_generation=m->generation;client_token=m->token;
 }
 memset(response,0,sizeof(*response));esp_http_client_handle_t client=worker_client;
 esp_err_t e=esp_http_client_set_url(client,url);
 if(e==ESP_OK)e=esp_http_client_set_header(client,"Content-Type","application/octet-stream");
 if(e==ESP_OK)e=esp_http_client_set_header(client,"Connection","keep-alive");
 if(e==ESP_OK)e=esp_http_client_set_post_field(client,(const char *)m->wire,m->length);
 int64_t started=esp_timer_get_time();
 if(e==ESP_OK){
  do {
   if(!message_current(m)||response->overflow||esp_timer_get_time()-started>=1500000){e=ESP_ERR_TIMEOUT;break;}
   // EAGAIN continues the same handle/request, never creates an application retry.
   e=esp_http_client_perform(client);
   if(e==ESP_ERR_HTTP_EAGAIN)vTaskDelay(pdMS_TO_TICKS(5));
  }while(e==ESP_ERR_HTTP_EAGAIN);
 }
 bool ok=e==ESP_OK&&message_current(m)&&!response->overflow&&response->content_type&&response->count==24&&
  esp_http_client_get_status_code(client)==200&&esp_http_client_get_content_length(client)==24&&!esp_http_client_is_chunked_response(client);
 uint8_t expected[24];h14_receipt_encode(m,expected);
 ok=ok&&memcmp(response->bytes,expected,24)==0;
 if(ok)memcpy(receipt,response->bytes,24);
 if(e!=ESP_OK)esp_http_client_cancel_request(client);
 if(!ok||m->kind==H14_END||m->kind==H14_CANCEL)close_client();
 memset(response,0,sizeof(*response));memset(expected,0,sizeof(expected));return ok;
}
static void network_worker(void *arg){
 (void)arg;
 for(;;){
  h14_message_t m={0};bool take=false,cancellation=false;
  portENTER_CRITICAL(&guard);
  if(cancel_pending){
   m.kind=H14_CANCEL;m.session=cancel_session;m.generation=cancel_generation;m.length=16;
   h14_cancel_encode(m.session,m.generation,m.wire);cancel_pending=false;take=true;cancellation=true;
  }else take=h14_network_take(&network,&m);
  if(take)worker_busy=true;
  portEXIT_CRITICAL(&guard);
  if(!take){vTaskDelay(pdMS_TO_TICKS(5));continue;}
  uint8_t receipt[24]={0};bool transported=send_message(&m,receipt),notify=false;
  portENTER_CRITICAL(&guard);
  if(!cancellation){
   bool current=h14_network_is_current(&network,&m);
   bool accepted=h14_network_ack(&network,&m,receipt,sizeof(receipt),transported);
   if(current&&!accepted){cancel_session=m.session;cancel_generation=m.generation;cancel_pending=true;notify=true;}
  }
  worker_busy=false;portEXIT_CRITICAL(&guard);
  if(cancellation)ESP_LOGW(TAG,"Cancel attempted once; remote receipt=%d (not guaranteed revocation)",transported);
  if(notify&&revoke_callback)revoke_callback(m.session,m.generation);
  memset(&m,0,sizeof(m));memset(receipt,0,sizeof(receipt));
 }
}
esp_err_t h14_net_init(uint32_t (*reader)(void),void (*revoked)(uint32_t,uint32_t)){
 privacy_reader=reader;revoke_callback=revoked;h14_network_reset(&network);
 return xTaskCreatePinnedToCore(network_worker,"net_sender",8192,NULL,4,NULL,0)==pdPASS?ESP_OK:ESP_ERR_NO_MEM;
}
void h14_net_status(void){
 portENTER_CRITICAL(&guard);bool e=enabled,r=link_ready,b=worker_busy;unsigned count=network.count,high=network.high_water;
 uint32_t s=network.session,g=network.generation,frames=network.acked_frames,samples=network.acked_samples;int state=network.state;portEXIT_CRITICAL(&guard);
 ESP_LOGI(TAG,"test_enabled=%d network_ready=%d state=%d session=%"PRIu32" generation=%"PRIu32" queue=%u/8 high=%u inflight=%d remote_acked_frames=%"PRIu32" samples=%"PRIu32"; no automatic transcribe",e,r,state,s,g,count,high,b,frames,samples);
}
