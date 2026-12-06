/* Real ESP-SR AFE integration. One worker owns all AFE calls and destruction.
 * Explicit operator mapping is a bench assertion, never a device measurement.
 */
#include "afe_board.h"
#include "afe_stream_core.h"
#include "mono_framer.h"
#include "network_adapter.h"
#include "board_pins.h"
#include <stdio.h>
#include <string.h>
#include <inttypes.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#include "driver/gpio.h"
#include "esp_afe_sr_iface.h"
#include "esp_afe_sr_models.h"
#include "esp_afe_config.h"
#include "esp_heap_caps.h"
#include "esp_psram.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "esp_random.h"
#include "model_path.h"

#define MONO_SAMPLES 16000
#define QUEUE_BLOCKS 8
#define FRAME_SLOTS ((MONO_SAMPLES+H13_FRAME_SAMPLES-1)/H13_FRAME_SAMPLES)
typedef struct {uint32_t generation,privacy;unsigned frames;int16_t raw[AUDIO_FRAME_SAMPLES*4];} raw_packet_t;
static QueueHandle_t queue;
static SemaphoreHandle_t mutex;
static h11_stream_gate_t gate;
static uint32_t (*read_privacy)(void);
static uint32_t start_privacy;
static bool ready,complete;
static size_t mono_count;
static int16_t *mono;
static uint8_t *frame_wire;
static uint16_t frame_lengths[FRAME_SLOTS];
static unsigned frame_count;
static uint32_t target_samples,stream_session;
static h13_framer_t framer;
static bool network_capture;
static const char *TAG="H14_AFE";

static bool privacy_ok(uint32_t p){return gpio_get_level(PIN_MIC_RUN)&&read_privacy&&read_privacy()==p;}
// Caller holds mutex; reset revokes queued items but does not promise storage zeroization.
static void clear_capture_locked(void){
    if(network_capture)h14_net_revoke(stream_session,framer.generation);
    network_capture=false;
    ready=false;complete=false;mono_count=0;
    h13_framer_revoke(&framer);frame_count=0;target_samples=0;
    memset(frame_lengths,0,sizeof(frame_lengths));
    if(frame_wire)memset(frame_wire,0,FRAME_SLOTS*H13_MAX_WIRE_BYTES);
    if(mono)memset(mono,0,MONO_SAMPLES*sizeof(*mono));
    if(queue)xQueueReset(queue);
}
/* Synchronous memory sink only. Caller holds mutex across push/finish and ACK.
 * This local receipt is not a network ACK or an authentication assertion. */
static bool memory_sink(void *context,const uint8_t *wire,size_t length,h13_frame_ack_t *ack){
    (void)context;bool tail;
    if(!frame_wire||!h13_frame_decode_header(wire,length,ack,&tail)||
       !h11_gate_accept(&gate,ack->generation,privacy_ok(start_privacy),true)||
       ack->session!=stream_session||ack->sequence!=frame_count||frame_count>=FRAME_SLOTS)return false;
    // Zero-wait bounded enqueue only; this task never performs HTTP/TLS.
    if(network_capture&&!h14_net_enqueue(wire,length))return false;
    memcpy(frame_wire+frame_count*H13_MAX_WIRE_BYTES,wire,length);
    frame_lengths[frame_count++]=(uint16_t)length;return true;
}
static void cancel_locked(void){h11_gate_cancel(&gate);clear_capture_locked();}
void h11_afe_cancel(void){
    if(!mutex)return;
    xSemaphoreTake(mutex,portMAX_DELAY);cancel_locked();xSemaphoreGive(mutex);
}
void h14_afe_network_revoked(uint32_t session,uint32_t generation){
    if(!mutex)return;
    xSemaphoreTake(mutex,portMAX_DELAY);
    if(network_capture&&stream_session==session&&framer.generation==generation)cancel_locked();
    xSemaphoreGive(mutex);
}
static void cancel_if_generation(uint32_t generation){
    xSemaphoreTake(mutex,portMAX_DELAY);
    if(h11_gate_cancel_if_generation(&gate,generation))clear_capture_locked();
    xSemaphoreGive(mutex);
}
static void afe_worker(void *arg){
    (void)arg;const esp_afe_sr_iface_t *api=NULL;esp_afe_sr_data_t *data=NULL;srmodel_list_t *models=NULL;
    int16_t *feed=NULL;size_t fill=0;int feed_frames=0;uint32_t owner=0;int64_t started=0;
    raw_packet_t packet;
    for(;;){
        xSemaphoreTake(mutex,portMAX_DELAY);bool active=gate.active;uint32_t generation=gate.generation,p=start_privacy;
        uint8_t slots[3];memcpy(slots,gate.slots,3);xSemaphoreGive(mutex);
        if(data&&(!active||generation!=owner||!privacy_ok(p))){
            // No concurrent caller can touch data: this worker owns feed/fetch/destroy.
            api->reset_buffer(data);api->destroy(data);data=NULL;
            if(feed){memset(feed,0,(size_t)feed_frames*3*sizeof(*feed));heap_caps_free(feed);feed=NULL;}
            if(models){esp_srmodel_deinit(models);models=NULL;}fill=0;
        }
        if(active&&!privacy_ok(p)){cancel_if_generation(generation);continue;}
        if(active&&!data){
            size_t internal_before=heap_caps_get_free_size(MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT);
            size_t external_before=heap_caps_get_free_size(MALLOC_CAP_SPIRAM);
            if(!esp_psram_is_initialized()||external_before<2*1024*1024||internal_before<64*1024){
                ESP_LOGE(TAG,"AFE denied: requires initialized PSRAM >=2MiB free and internal >=64KiB free");cancel_if_generation(generation);continue;
            }
            models=esp_srmodel_init("model");
            if(!models){ESP_LOGE(TAG,"model partition unavailable");cancel_if_generation(generation);continue;}
            afe_config_t *cfg=afe_config_init("MMR",models,AFE_TYPE_SR,AFE_MODE_LOW_COST);
            if(!cfg){esp_srmodel_deinit(models);models=NULL;cancel_if_generation(generation);continue;}
            cfg->vad_model_name=esp_srmodel_filter(models,ESP_VADN_PREFIX,NULL);
            if(!cfg->vad_model_name){afe_config_free(cfg);esp_srmodel_deinit(models);models=NULL;ESP_LOGE(TAG,"Required vadnet model missing");cancel_if_generation(generation);continue;}
            cfg->aec_init=true;cfg->se_init=true;cfg->ns_init=true;cfg->afe_ns_mode=AFE_NS_MODE_WEBRTC;
            cfg->vad_init=true;cfg->wakenet_init=false;cfg->agc_init=false;
            cfg->memory_alloc_mode=AFE_MEMORY_ALLOC_MORE_PSRAM;cfg->afe_ringbuf_size=20;
            api=esp_afe_handle_from_config(cfg);data=api?api->create_from_config(cfg):NULL;afe_config_free(cfg);
            if(!data){esp_srmodel_deinit(models);models=NULL;ESP_LOGE(TAG,"AFE create failed");cancel_if_generation(generation);continue;}
            owner=generation;feed_frames=api->get_feed_chunksize(data);
            int channels=api->get_feed_channel_num(data),fetch_frames=api->get_fetch_chunksize(data);
            ESP_LOGI(TAG,"ACTUAL_DEVICE_API feed=%d ch=%d fetch=%d internal_before=%u after=%u psram_before=%u after=%u",
                feed_frames,channels,fetch_frames,(unsigned)internal_before,(unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT),
                (unsigned)external_before,(unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM));
            if(feed_frames<=0||feed_frames>2048||channels!=3||fetch_frames<=0||fetch_frames>H13_MAX_CHUNK_SAMPLES||heap_caps_get_free_size(MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT)<32*1024){cancel_if_generation(generation);continue;}
            feed=heap_caps_calloc((size_t)feed_frames*3,sizeof(*feed),MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT);
            if(!feed){cancel_if_generation(generation);continue;}
            fill=0;started=esp_timer_get_time();
            xSemaphoreTake(mutex,portMAX_DELAY);
            if(h11_gate_accept(&gate,owner,privacy_ok(p),true))ready=true;
            xSemaphoreGive(mutex);
        }
        // Checked even when no input packet arrives; stale owners cannot expire a new session.
        xSemaphoreTake(mutex,portMAX_DELAY);
        bool timed=data&&h11_gate_timed_out(&gate,owner,started,esp_timer_get_time());
        if(timed)cancel_locked();
        xSemaphoreGive(mutex);
        if(timed){ESP_LOGE(TAG,"AFE no complete output within 5s; cancel owner");continue;}
        if(xQueueReceive(queue,&packet,pdMS_TO_TICKS(10))!=pdTRUE)continue;
        xSemaphoreTake(mutex,portMAX_DELAY);
        bool valid=data&&ready&&packet.generation==owner&&h11_gate_accept(&gate,packet.generation,privacy_ok(packet.privacy),packet.privacy==start_privacy);
        xSemaphoreGive(mutex);
        if(!valid){memset(&packet,0,sizeof(packet));continue;}
        for(unsigned offset=0;offset<packet.frames;){
            size_t n=packet.frames-offset;if(n>(size_t)feed_frames-fill)n=(size_t)feed_frames-fill;
            if(!h11_map_raw4_le((const uint8_t *)(packet.raw+offset*4),n*8,slots,feed+fill*3,((size_t)feed_frames-fill)*3)){cancel_if_generation(generation);break;}
            fill+=n;offset+=n;
            if(fill==(size_t)feed_frames){
                xSemaphoreTake(mutex,portMAX_DELAY);
                bool feed_current=h11_gate_accept(&gate,owner,privacy_ok(packet.privacy),packet.privacy==start_privacy);
                xSemaphoreGive(mutex);
                if(!feed_current){cancel_if_generation(owner);break;}
                int consumed=api->feed(data,feed);memset(feed,0,(size_t)feed_frames*3*sizeof(*feed));fill=0;
                if(consumed<=0){ESP_LOGE(TAG,"AFE feed failed %d",consumed);cancel_if_generation(generation);break;}
                // Non-blocking fetch lets the same owner service cancellation without a 2s blocking fetch.
                for(unsigned k=0;k<8;k++){
                    afe_fetch_result_t *out=api->fetch_with_delay(data,0);
                    if(!out||out->ret_value!=ESP_OK)break;
                    if(!out->data||out->data_size<=0||out->data_size%2||out->data_size>H13_MAX_CHUNK_SAMPLES*2){cancel_if_generation(generation);break;}
                    xSemaphoreTake(mutex,portMAX_DELAY);
                    if(h11_gate_accept(&gate,owner,privacy_ok(packet.privacy),packet.privacy==start_privacy)){
                        // Capture the explicitly requested window; later fetch samples are outside this recording.
                        size_t take=(size_t)out->data_size/2;if(take>target_samples-mono_count)take=target_samples-mono_count;
                        h13_frame_result_t result=h13_framer_push(&framer,stream_session,owner,out->data,take);
                        if(result!=H13_OK){cancel_locked();ESP_LOGE(TAG,"Framer rejected current output %d",result);}
                        else {
                            memcpy(mono+mono_count,out->data,take*sizeof(*mono));mono_count+=take;
                            if(mono_count==target_samples){
                                if(h13_framer_finish(&framer,stream_session,owner)!=H13_OK)cancel_locked();
                                else if(network_capture&&!h14_net_end(stream_session,owner))cancel_locked();
                                else {complete=true;ready=false;gate.active=false;ESP_LOGI(TAG,"Local AFE window complete; network end only queued if explicitly enabled, not remote acceptance/transcription");}
                            }
                        }
                    }
                    xSemaphoreGive(mutex);
                }
            }
        }
        memset(&packet,0,sizeof(packet));

    }
}
esp_err_t h11_afe_init(uint32_t nonce,uint32_t (*reader)(void)){
    read_privacy=reader;h11_gate_reset(&gate,nonce);mutex=xSemaphoreCreateMutex();queue=xQueueCreate(QUEUE_BLOCKS,sizeof(raw_packet_t));
    if(!mutex||!queue)return ESP_ERR_NO_MEM;
    if(esp_psram_is_initialized()){
        mono=heap_caps_calloc(MONO_SAMPLES,sizeof(*mono),MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT);
        frame_wire=heap_caps_calloc(FRAME_SLOTS,H13_MAX_WIRE_BYTES,MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT);
    }
    if(!mono||!frame_wire)ESP_LOGW(TAG,"No AFE capture/framing buffer; RAW4 remains available");
    return xTaskCreatePinnedToCore(afe_worker,"afe_owner",8192,NULL,5,NULL,1)==pdPASS?ESP_OK:ESP_ERR_NO_MEM;
}
esp_err_t h11_afe_start(uint32_t nonce,const uint8_t slots[3]){
    return h13_afe_start_samples(nonce,slots,MONO_SAMPLES);
}
static esp_err_t start_samples(uint32_t nonce,const uint8_t slots[3],uint32_t samples,bool network_mode){
    if(!samples||samples>MONO_SAMPLES)return ESP_ERR_INVALID_SIZE;
    if(network_mode&&samples<1600)return ESP_ERR_INVALID_SIZE;
    if(!mutex||!mono||!frame_wire||!privacy_ok(read_privacy()))return ESP_ERR_INVALID_STATE;
    xSemaphoreTake(mutex,portMAX_DELAY);cancel_locked();start_privacy=read_privacy();
    bool ok=h11_gate_begin(&gate,nonce,slots,true);
    if(ok){
        stream_session=esp_random();if(!stream_session)stream_session=1;target_samples=samples;
        ok=h13_framer_begin(&framer,stream_session,gate.generation,samples,memory_sink,NULL);
        if(ok&&network_mode){network_capture=true;ok=h14_net_begin(stream_session,gate.generation,samples,start_privacy);}
    }
    if(!ok)cancel_locked();
    xSemaphoreGive(mutex);return ok?ESP_OK:ESP_ERR_INVALID_ARG;
}
esp_err_t h13_afe_start_samples(uint32_t nonce,const uint8_t slots[3],uint32_t samples){return start_samples(nonce,slots,samples,false);}
esp_err_t h14_afe_start_network(uint32_t nonce,const uint8_t slots[3],uint32_t samples){return start_samples(nonce,slots,samples,true);}
esp_err_t h11_afe_push(const int16_t *raw4,unsigned frames){
    if(!queue||!mutex)return ESP_OK;
    if(!raw4||frames==0||frames>AUDIO_FRAME_SAMPLES)return ESP_ERR_INVALID_SIZE;
    raw_packet_t packet={0};esp_err_t result=ESP_OK;
    // Producer send and all resets serialize with generation transitions.
    xSemaphoreTake(mutex,portMAX_DELAY);
    if(ready&&gate.active){
        packet.generation=gate.generation;packet.privacy=start_privacy;
        if(!privacy_ok(packet.privacy))cancel_locked();
        else {
            packet.frames=frames;memcpy(packet.raw,raw4,frames*8);
            if(xQueueSend(queue,&packet,0)!=pdTRUE){cancel_locked();result=ESP_ERR_TIMEOUT;}
        }
    }
    xSemaphoreGive(mutex);memset(&packet,0,sizeof(packet));return result;
}
void h11_afe_dump(void){
    if(!mutex)return;
    xSemaphoreTake(mutex,portMAX_DELAY);uint32_t epoch=gate.generation,p=start_privacy;uint8_t slots[3];memcpy(slots,gate.slots,3);
    if(network_capture){xSemaphoreGive(mutex);ESP_LOGW(TAG,"Network capture has no local replay dump; use status/cancel or start a separate local capture");return;}
    size_t samples=target_samples;bool valid=complete&&mono_count==samples&&samples>0&&privacy_ok(p);xSemaphoreGive(mutex);
    if(!valid){h11_afe_cancel();ESP_LOGW(TAG,"No current completed AFE output");return;}
    printf("AFE_PCM16LE_HEX samples=%u rate=16000 channels=1 mapping=operator_attested slots=%u,%u,%u NO_NETWORK\n",(unsigned)samples,slots[0],slots[1],slots[2]);
    for(size_t i=0;i<samples;i++){
        xSemaphoreTake(mutex,portMAX_DELAY);valid=complete&&gate.generation==epoch&&privacy_ok(p);uint16_t sample=valid?(uint16_t)mono[i]:0;xSemaphoreGive(mutex);
        if(!valid){h11_afe_cancel();puts("\nAFE_ABORT_PRIVACY");return;}
        printf("%02x%02x",sample&255,sample>>8);if(i%32==31)putchar('\n');
    }if(samples%32)putchar('\n');puts("AFE_END");h11_afe_cancel();
}
void h13_afe_frame_dump(void){
    if(!mutex)return;
    xSemaphoreTake(mutex,portMAX_DELAY);
    if(network_capture){xSemaphoreGive(mutex);ESP_LOGW(TAG,"Network capture has no local replay dump; use status/cancel");return;}
    uint32_t epoch=gate.generation,p=start_privacy,session=stream_session;
    unsigned count=frame_count,samples=target_samples;
    bool valid=complete&&framer.state==H13_COMPLETE&&mono_count==samples&&privacy_ok(p);
    xSemaphoreGive(mutex);
    if(!valid){cancel_if_generation(epoch);ESP_LOGW(TAG,"No current completed frames");return;}
    printf("H13_FRAMES_HEX frames=%u samples=%u rate=16000 session=%"PRIu32" generation=%"PRIu32" NO_NETWORK\n",count,samples,session,epoch);
    for(unsigned n=0;n<count;n++){
        xSemaphoreTake(mutex,portMAX_DELAY);
        valid=complete&&gate.generation==epoch&&stream_session==session&&privacy_ok(p);
        unsigned length=valid?frame_lengths[n]:0;
        xSemaphoreGive(mutex);
        if(!valid||length<=H13_HEADER_BYTES||length>H13_MAX_WIRE_BYTES){cancel_if_generation(epoch);puts("H13_ABORT_PRIVACY");return;}
        for(unsigned i=0;i<length;i++){
            xSemaphoreTake(mutex,portMAX_DELAY);
            valid=complete&&gate.generation==epoch&&stream_session==session&&privacy_ok(p);
            uint8_t value=valid?frame_wire[n*H13_MAX_WIRE_BYTES+i]:0;
            xSemaphoreGive(mutex);
            if(!valid){cancel_if_generation(epoch);puts("\nH13_ABORT_PRIVACY");return;}
            printf("%02x",value);
        }putchar('\n');
    }
    xSemaphoreTake(mutex,portMAX_DELAY);
    valid=complete&&gate.generation==epoch&&stream_session==session&&privacy_ok(p);
    xSemaphoreGive(mutex);
    puts(valid?"H13_END":"H13_ABORT_PRIVACY");cancel_if_generation(epoch);
}
void h11_afe_status(void){
    if(!mutex)return;
    xSemaphoreTake(mutex,portMAX_DELAY);
    ESP_LOGI(TAG,"AFE active=%d ready=%d completed=%d samples=%u generation=%"PRIu32" slots=%u,%u,%u (operator assertion; no board proof)",gate.active,ready,complete,(unsigned)mono_count,gate.generation,gate.slots[0],gate.slots[1],gate.slots[2]);
    xSemaphoreGive(mutex);
}
