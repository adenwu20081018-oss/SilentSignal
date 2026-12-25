# Reuses the original LED, OLED and PWM drivers straight from firmware/components.
# Only the microphone driver is a copy (see MIC_ml.c).
set(ORIGINAL "${CMAKE_CURRENT_LIST_DIR}/../../../../firmware/components")
idf_component_register(
    SRCS "MIC_ml.c" "${ORIGINAL}/LED/LED.c" "${ORIGINAL}/OLED/OLED.c" "${ORIGINAL}/PWM/PWM.c"
    INCLUDE_DIRS "." "${ORIGINAL}/LED" "${ORIGINAL}/OLED" "${ORIGINAL}/PWM" "${ORIGINAL}/MIC"
    REQUIRES driver freertos)
target_compile_options(${COMPONENT_LIB} PRIVATE -ffast-math -O3 -Wno-error=format= -Wno-format)
