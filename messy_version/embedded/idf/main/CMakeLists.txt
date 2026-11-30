get_filename_component(REPO "${CMAKE_CURRENT_LIST_DIR}/../../.." ABSOLUTE)
idf_component_register(
  SRCS "main.c" "algos.c"
  INCLUDE_DIRS "." "${REPO}/security/src"
  PRIV_REQUIRES freertos esp_timer esp_hw_support esp_driver_usb_serial_jtag esp_driver_gpio
                alg_ascon alg_sipcon64 alg_tinyjambu alg_xoodyak alg_giftcofb
                alg_grain alg_sparkle alg_elephant alg_isap alg_photonbeetle
                alg_romulus)
