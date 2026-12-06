idf_component_register(SRCS "board_main.c" "safety_core.c" "afe_board.c" "afe_stream_core.c" "mono_framer.c" "network_core.c" "network_adapter.c" "network_test_config.c"
  INCLUDE_DIRS "." REQUIRES esp_driver_gpio esp_driver_i2c esp_driver_i2s
  esp_codec_dev esp_timer esp_system esp_hw_support esp_psram espressif__esp-sr esp_http_client esp_netif esp_event)
