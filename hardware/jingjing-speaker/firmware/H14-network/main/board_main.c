// H14 test-only async network integration, disabled by default; no production credentials or resumed tasks.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <inttypes.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/queue.h"
#include "driver/gpio.h"
#include "driver/i2c_master.h"
#include "driver/i2s_tdm.h"
#include "driver/i2s_std.h"
#include "esp_codec_dev_defaults.h"
#include "esp_log.h"
#include "esp_random.h"
#include "esp_timer.h"
#include "esp_system.h"
#include "board_pins.h"
#include "safety_core.h"
#include "afe_board.h"
#include "network_adapter.h"

static const char *TAG="H14";
static i2s_chan_handle_t rx,tx;
static i2c_master_bus_handle_t bus;
static const audio_codec_if_t *adc,*dac;
static QueueHandle_t commands;
static h10_safety_t safety;
static volatile uint32_t privacy_epoch;
static volatile bool console_abort;
static int16_t raw_capture[RAW_CAPTURE_FRAMES*4];
static size_t captured;
static uint32_t capture_epoch;
static bool last_run;
typedef struct {char line[112];} command_t;

static void pa_off(void){gpio_set_level(PIN_PA,0);}
static void erase_capture(void){memset(raw_capture,0,sizeof(raw_capture));captured=0;safety.raw_capture=false;}
static void fail_closed(const char *where,esp_err_t code){
    pa_off();h10_fault(&safety);erase_capture();h11_afe_cancel();
    ESP_LOGE(TAG,"FAULT %s %s; reboot required, no retry/playback",where,esp_err_to_name(code));
}
static void IRAM_ATTR privacy_isr(void *arg){(void)arg;privacy_epoch++;}
static uint32_t get_privacy_epoch(void){return privacy_epoch;}
static esp_err_t initialize_clocks(void){
    i2s_chan_config_t r=I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_0,I2S_ROLE_MASTER);
    r.dma_desc_num=6;r.dma_frame_num=AUDIO_FRAME_SAMPLES;
    ESP_ERROR_CHECK_WITHOUT_ABORT(i2s_new_channel(&r,NULL,&rx));
    if(!rx)return ESP_FAIL;
    i2s_tdm_config_t a={
        .clk_cfg=I2S_TDM_CLK_DEFAULT_CONFIG(AUDIO_RATE),
        .slot_cfg=I2S_TDM_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_16BIT,I2S_SLOT_MODE_STEREO,
                    I2S_TDM_SLOT0|I2S_TDM_SLOT1|I2S_TDM_SLOT2|I2S_TDM_SLOT3),
        .gpio_cfg={.mclk=PIN_MCLK,.bclk=PIN_ADC_BCLK,.ws=PIN_ADC_WS,.dout=I2S_GPIO_UNUSED,.din=PIN_ADC_DIN}
    };
    a.clk_cfg.mclk_multiple=I2S_MCLK_MULTIPLE_256;
    a.slot_cfg.slot_bit_width=I2S_SLOT_BIT_WIDTH_16BIT;
    a.slot_cfg.total_slot=4;a.slot_cfg.ws_width=32;a.slot_cfg.left_align=true;
    esp_err_t e=i2s_channel_init_tdm_mode(rx,&a);if(e!=ESP_OK)return e;
    e=i2s_channel_enable(rx);if(e!=ESP_OK)return e; // MCLK comes from RX, retained while privacy-muted.
    i2s_chan_config_t t=I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_1,I2S_ROLE_MASTER);
    t.dma_desc_num=6;t.dma_frame_num=AUDIO_FRAME_SAMPLES;t.auto_clear=true;
    e=i2s_new_channel(&t,&tx,NULL);if(e!=ESP_OK)return e;
    i2s_std_config_t d={
        .clk_cfg=I2S_STD_CLK_DEFAULT_CONFIG(AUDIO_RATE),
        .slot_cfg=I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_16BIT,I2S_SLOT_MODE_STEREO),
        .gpio_cfg={.mclk=I2S_GPIO_UNUSED,.bclk=PIN_DAC_BCLK,.ws=PIN_DAC_WS,.dout=PIN_DAC_DOUT,.din=I2S_GPIO_UNUSED}
    };
    d.clk_cfg.mclk_multiple=I2S_MCLK_MULTIPLE_256;
    d.slot_cfg.slot_bit_width=I2S_SLOT_BIT_WIDTH_16BIT;d.slot_cfg.ws_width=16;
    e=i2s_channel_init_std_mode(tx,&d);if(e!=ESP_OK)return e;
    return i2s_channel_enable(tx);
}
static esp_err_t expect_reg(const audio_codec_if_t *c,const char *name,int reg,int mask,int expected){
    int value=0;esp_err_t e=c->get_reg(c,reg,&value);
    ESP_LOGI(TAG,"READBACK %s reg=%02x actual=%02x mask=%02x expected=%02x",name,reg,value,mask,expected);
    return e!=ESP_OK?e:((value&mask)==expected?ESP_OK:ESP_ERR_INVALID_RESPONSE);
}
#define TRY(x) do{esp_err_t e_=(x);if(e_!=ESP_OK)return e_;}while(0)
static esp_err_t initialize_codecs(void){
    i2c_master_bus_config_t c={.i2c_port=I2C_NUM_0,.sda_io_num=PIN_SDA,.scl_io_num=PIN_SCL,
        .clk_source=I2C_CLK_SRC_DEFAULT,.glitch_ignore_cnt=7,.flags.enable_internal_pullup=false};
    TRY(i2c_new_master_bus(&c,&bus));
    TRY(i2c_master_probe(bus,0x40,100));TRY(i2c_master_probe(bus,0x18,100));
    audio_codec_i2c_cfg_t ci={.port=I2C_NUM_0,.addr=0x80,.bus_handle=bus,.clock_speed_hz=100000};
    const audio_codec_ctrl_if_t *ac=audio_codec_new_i2c_ctrl(&ci);if(!ac)return ESP_FAIL;
    es7210_codec_cfg_t ad={.ctrl_if=ac,.master_mode=false,.mic_selected=0x0f,.mclk_div=256};
    adc=es7210_codec_new(&ad);if(!adc)return ESP_FAIL;
    ci.addr=0x30;const audio_codec_ctrl_if_t *dc=audio_codec_new_i2c_ctrl(&ci);if(!dc)return ESP_FAIL;
    // Vendor PA ownership explicitly disabled: only this board's safety path owns GPIO48.
    es8311_codec_cfg_t da={.ctrl_if=dc,.gpio_if=NULL,.codec_mode=ESP_CODEC_DEV_WORK_MODE_DAC,
        .pa_pin=-1,.master_mode=false,.use_mclk=true,.no_dac_ref=true,.mclk_div=256};
    dac=es8311_codec_new(&da);if(!dac)return ESP_FAIL;
    esp_codec_dev_sample_info_t af={.bits_per_sample=16,.channel=4,.channel_mask=15,.sample_rate=AUDIO_RATE,.mclk_multiple=256};
    esp_codec_dev_sample_info_t df={.bits_per_sample=16,.channel=2,.channel_mask=3,.sample_rate=AUDIO_RATE,.mclk_multiple=256};
    TRY(adc->set_fs(adc,&af));TRY(adc->enable(adc,true));
    TRY(adc->set_mic_channel_gain(adc,3,30));TRY(adc->set_mic_channel_gain(adc,12,0));
    TRY(dac->set_fs(dac,&df));TRY(dac->enable(dac,true));TRY(dac->set_vol(dac,0));TRY(dac->mute(dac,true));
    // Explicit readback catches vendor set_fs paths that do not propagate every write error.
    TRY(expect_reg(adc,"ES7210",0x08,0x01,0x00));
    TRY(expect_reg(adc,"ES7210",0x11,0xff,0x60));
    TRY(expect_reg(adc,"ES7210",0x02,0xff,0xc1));
    TRY(expect_reg(adc,"ES7210",0x07,0xff,0x20));
    TRY(expect_reg(adc,"ES7210",0x12,0x03,0x02));
    TRY(expect_reg(adc,"ES7210",0x06,0x02,0x00));
    TRY(expect_reg(dac,"ES8311",0x00,0x40,0));
    TRY(expect_reg(dac,"ES8311",0x01,0xc0,0));
    TRY(expect_reg(dac,"ES8311",0x02,0xf8,0));
    TRY(expect_reg(dac,"ES8311",0x05,0xff,0));
    TRY(expect_reg(dac,"ES8311",0x07,0x3f,0));
    TRY(expect_reg(dac,"ES8311",0x08,0xff,0xff));
    TRY(expect_reg(dac,"ES8311",0x09,0x1f,0x0c));
    return ESP_OK;
}
static void cancel_all(void){
    pa_off();h10_cancel(&safety);erase_capture();h11_afe_cancel();
    if(dac&&dac->mute&&dac->mute(dac,true)!=ESP_OK){fail_closed("cancel DAC mute",ESP_FAIL);return;}
    if(safety.initialized&&!safety.fault){
        // Stop DMA and replace ALL six TX buffers, so a later explicit tone cannot release old samples.
        static const int16_t silence[6*AUDIO_FRAME_SAMPLES*2]={0};size_t loaded=0;
        esp_err_t e=i2s_channel_disable(tx);
        if(e==ESP_OK)e=i2s_channel_preload_data(tx,silence,sizeof(silence),&loaded);
        if(e==ESP_OK&&loaded!=sizeof(silence))e=ESP_FAIL;
        if(e==ESP_OK)e=i2s_channel_enable(tx);
        if(e!=ESP_OK)fail_closed("cancel TX flush",e);
    }
}
static void handle_command(const char *line){
    uint32_t nonce=0;int consumed=0;unsigned m1=99,m2=99,ref=99,samples=0;int64_t now=esp_timer_get_time();
    if(strcmp(line,"status")==0){
        ESP_LOGI(TAG,"boot=%08"PRIx32" ready=%d fault=%d PA=%d mic_run=%d capture_frames=%u epoch=%"PRIu32,
            safety.boot_nonce,safety.initialized,safety.fault,safety.pa_permit,gpio_get_level(PIN_MIC_RUN),(unsigned)captured,safety.generation);
        h11_afe_status();
        h14_net_status();
    }else if(strcmp(line,"cancel")==0||strcmp(line,"clear")==0||strcmp(line,"link_reset")==0){cancel_all();
    }else if(strcmp(line,"capture100")==0){
        cancel_all();if(safety.initialized&&!safety.fault&&gpio_get_level(PIN_MIC_RUN)&&now>=safety.mic_settle_until_us){
            capture_epoch=privacy_epoch;safety.raw_capture=true;
        }else ESP_LOGW(TAG,"Capture denied: init/fault/mute/settle gate");
    }else if(strcmp(line,"dump")==0){
        if(safety.raw_capture||captured!=RAW_CAPTURE_FRAMES||!gpio_get_level(PIN_MIC_RUN)||privacy_epoch!=capture_epoch){erase_capture();ESP_LOGW(TAG,"No valid completed raw capture");return;}
        printf("RAW4_PCM16LE_HEX frames=%u rate=16000 order=candidate_1_3_2_4 NO_AEC\n",(unsigned)captured);
        for(size_t i=0;i<captured*4;i++){
            if(!gpio_get_level(PIN_MIC_RUN)||privacy_epoch!=capture_epoch){erase_capture();printf("\nRAW_ABORT_PRIVACY\n");return;}
            uint16_t x=(uint16_t)raw_capture[i];printf("%02x%02x",x&255,x>>8);
            if(i%32==31)putchar('\n');
        }erase_capture();puts("RAW_END");
    }else if(sscanf(line,"afe1000 %"SCNx32" %u %u %u I_MEASURED_SLOT_MAPPING%n",&nonce,&m1,&m2,&ref,&consumed)==4&&consumed>0&&line[consumed]==0){
        cancel_all();
        if(safety.initialized&&!safety.fault&&m1<4&&m2<4&&ref<4&&now>=safety.mic_settle_until_us){
            uint8_t slots[3]={(uint8_t)m1,(uint8_t)m2,(uint8_t)ref};
            ESP_LOGW(TAG,"AFE operator mapping assertion: %s; not measured by firmware",esp_err_to_name(h11_afe_start(nonce,slots)));
        }else ESP_LOGW(TAG,"AFE denied: init/fault/settle/slots");
    }else if(sscanf(line,"afe_samples %"SCNx32" %u %u %u %u I_MEASURED_SLOT_MAPPING%n",&nonce,&m1,&m2,&ref,&samples,&consumed)==5&&consumed>0&&line[consumed]==0){
        cancel_all();
        if(safety.initialized&&!safety.fault&&m1<4&&m2<4&&ref<4&&now>=safety.mic_settle_until_us){
            uint8_t slots[3]={(uint8_t)m1,(uint8_t)m2,(uint8_t)ref};
            ESP_LOGW(TAG,"AFE bounded sample capture: %s; mapping remains operator attested",esp_err_to_name(h13_afe_start_samples(nonce,slots,samples)));
        }else ESP_LOGW(TAG,"AFE denied: init/fault/settle/slots");
    }else if(strcmp(line,"afedump")==0){h11_afe_dump();
    }else if(strcmp(line,"framedump")==0){h13_afe_frame_dump();
    }else if(sscanf(line,"net_enable %"SCNx32" I_USE_TEST_CONFIGURATION%n",&nonce,&consumed)==1&&consumed>0&&line[consumed]==0){
        cancel_all();
        ESP_LOGW(TAG,"Test network enable: %s",nonce==safety.boot_nonce?esp_err_to_name(h14_net_enable_test()):"invalid boot nonce");
    }else if(sscanf(line,"net_capture %"SCNx32" %u %u %u %u I_MEASURED_SLOT_MAPPING I_USE_TEST_CONFIGURATION%n",&nonce,&m1,&m2,&ref,&samples,&consumed)==5&&consumed>0&&line[consumed]==0){
        cancel_all();
        if(safety.initialized&&!safety.fault&&m1<4&&m2<4&&ref<4&&now>=safety.mic_settle_until_us){
            uint8_t slots[3]={(uint8_t)m1,(uint8_t)m2,(uint8_t)ref};
            ESP_LOGW(TAG,"Explicit frame-only network capture: %s",esp_err_to_name(h14_afe_start_network(nonce,slots,samples)));
        }else ESP_LOGW(TAG,"Network capture denied: init/fault/settle/slots");
    }else if(sscanf(line,"arm %"SCNx32" I_HAVE_5V3A_LOAD_SCOPE%n",&nonce,&consumed)==1&&consumed>0&&line[consumed]==0){
        cancel_all();ESP_LOGW(TAG,"BENCH ARM %s (10s, not supply telemetry)",h10_arm(&safety,nonce,now)?"accepted":"denied");
    }else if(sscanf(line,"tone %"SCNx32"%n",&nonce,&consumed)==1&&consumed>0&&line[consumed]==0){
        if(h10_tone(&safety,nonce,now)){if(dac->mute(dac,false)!=ESP_OK)fail_closed("DAC unmute",ESP_FAIL);}
        else {cancel_all();ESP_LOGW(TAG,"Tone denied");}
    }else ESP_LOGW(TAG,"Commands: status | capture100 | dump | clear | cancel | link_reset | afe1000 <boothex> <mic1slot> <mic2slot> <refslot> I_MEASURED_SLOT_MAPPING | afe_samples <boothex> <m1> <m2> <ref> <1..16000> I_MEASURED_SLOT_MAPPING | afedump | framedump | arm <boothex> I_HAVE_5V3A_LOAD_SCOPE | tone <boothex>");
}
static void console_task(void *arg){
    (void)arg;command_t c={0};size_t n=0;int ch;bool discard=false;
    for(;;){ch=getchar();if(ch==EOF){clearerr(stdin);vTaskDelay(pdMS_TO_TICKS(20));continue;}
        if(ch=='\r'||ch=='\n'){if(n&&!discard){c.line[n]=0;if(xQueueSend(commands,&c,pdMS_TO_TICKS(20))!=pdTRUE)console_abort=true;}n=0;discard=false;continue;}
        if(discard)continue;
        if(ch>=32&&ch<127&&n<sizeof(c.line)-1)c.line[n++]=(char)ch;
        else if(n>=sizeof(c.line)-1){n=0;discard=true;console_abort=true;}
    }
}
void app_main(void){
    // First application hardware action: preload LOW then enable output. ROM/bootloader interval still relies on physical 10k pulldown.
    gpio_set_level(PIN_PA,0);
    gpio_config_t pa={.pin_bit_mask=1ULL<<PIN_PA,.mode=GPIO_MODE_OUTPUT,.pull_up_en=GPIO_PULLUP_DISABLE,.pull_down_en=GPIO_PULLDOWN_ENABLE};
    ESP_ERROR_CHECK(gpio_config(&pa));pa_off();
    h10_reset(&safety,esp_random());
    gpio_config_t mic={.pin_bit_mask=1ULL<<PIN_MIC_RUN,.mode=GPIO_MODE_INPUT,.intr_type=GPIO_INTR_ANYEDGE};
    ESP_ERROR_CHECK(gpio_config(&mic));ESP_ERROR_CHECK(gpio_install_isr_service(0));ESP_ERROR_CHECK(gpio_isr_handler_add(PIN_MIC_RUN,privacy_isr,NULL));
    last_run=gpio_get_level(PIN_MIC_RUN);safety.mic_settle_until_us=esp_timer_get_time()+100000;
    commands=xQueueCreate(4,sizeof(command_t));if(!commands){fail_closed("command queue",ESP_ERR_NO_MEM);return;}
    ESP_LOGI(TAG,"H14 BOARD DIAGNOSTIC boot=%08"PRIx32" reset=%d; RAW4/PA-off default, AFE mapping unconfirmed, test network disabled; no CC/VIN telemetry or TTS",safety.boot_nonce,esp_reset_reason());
    esp_err_t e=initialize_clocks();if(e==ESP_OK)e=initialize_codecs();
    if(e==ESP_OK){
        int16_t silence[AUDIO_FRAME_SAMPLES*2]={0};size_t n=0;
        e=i2s_channel_write(tx,silence,sizeof(silence),&n,30);
        if(e==ESP_OK&&n!=sizeof(silence))e=ESP_FAIL;
    }
    if(e!=ESP_OK)fail_closed("initialize/prime silence",e);else safety.initialized=true;
    if(h11_afe_init(safety.boot_nonce,get_privacy_epoch)!=ESP_OK)fail_closed("AFE worker setup",ESP_ERR_NO_MEM);
    if(h14_net_init(get_privacy_epoch,h14_afe_network_revoked)!=ESP_OK)fail_closed("Network worker setup",ESP_ERR_NO_MEM);
    if(xTaskCreate(console_task,"bench_console",4096,NULL,4,NULL)!=pdPASS)fail_closed("console task",ESP_ERR_NO_MEM);
    static int16_t input[AUDIO_FRAME_SAMPLES*4],output[AUDIO_FRAME_SAMPLES*2];
    static const int16_t tone[16]={0,397,733,957,1036,957,733,397,0,-397,-733,-957,-1036,-957,-733,-397};
    unsigned phase=0;uint32_t seen_privacy=privacy_epoch;
    for(;;){
        if(console_abort){console_abort=false;xQueueReset(commands);cancel_all();}
        command_t c;while(!console_abort&&xQueueReceive(commands,&c,0)==pdTRUE)handle_command(c.line);
        bool run=gpio_get_level(PIN_MIC_RUN);uint32_t pe=privacy_epoch;
        if(run!=last_run||pe!=seen_privacy){erase_capture();h11_afe_cancel();safety.mic_settle_until_us=esp_timer_get_time()+100000;last_run=run;seen_privacy=pe;}
        if(!safety.initialized||safety.fault){pa_off();vTaskDelay(pdMS_TO_TICKS(10));continue;}
        size_t got=0,written=0;uint32_t before=privacy_epoch;
        e=i2s_channel_read(rx,input,sizeof(input),&got,30);
        if(e!=ESP_OK||got!=sizeof(input)){fail_closed("RX DMA",e==ESP_OK?ESP_FAIL:e);continue;}
        if(safety.raw_capture&&run&&gpio_get_level(PIN_MIC_RUN)&&before==privacy_epoch&&privacy_epoch==capture_epoch){
            size_t frames=got/8;if(frames>RAW_CAPTURE_FRAMES-captured)frames=RAW_CAPTURE_FRAMES-captured;
            memcpy(raw_capture+captured*4,input,frames*8);captured+=frames;
            if(captured==RAW_CAPTURE_FRAMES){safety.raw_capture=false;ESP_LOGI(TAG,"Raw capture complete; explicit dump required");}
        }else if(!run||before!=privacy_epoch)erase_capture();
        if(run&&gpio_get_level(PIN_MIC_RUN)&&before==privacy_epoch&&esp_timer_get_time()>=safety.mic_settle_until_us){
            e=h11_afe_push(input,(unsigned)(got/8));if(e!=ESP_OK){memset(input,0,sizeof(input));fail_closed("AFE input queue",e);continue;}
        }
        memset(input,0,sizeof(input));bool active=h10_tick(&safety,esp_timer_get_time());
        for(unsigned i=0;i<AUDIO_FRAME_SAMPLES;i++){int16_t sample=active?tone[phase++%16]:0;output[2*i]=sample;output[2*i+1]=sample;}
        if(!active)pa_off();
        e=i2s_channel_write(tx,output,sizeof(output),&written,30);
        if(e!=ESP_OK||written!=sizeof(output)){fail_closed("TX DMA",e==ESP_OK?ESP_FAIL:e);continue;}
        // Enable only after a successful initialized TX write for an explicit, current-boot bounded tone.
        gpio_set_level(PIN_PA,(active&&h10_tick(&safety,esp_timer_get_time()))?1:0);
    }
}
