idf_component_register(SRCS "sm_features.c" "sm_engine.c" "sm_model.c" "sm_infer.cc"
                       INCLUDE_DIRS "include"
                       PRIV_REQUIRES esp-tflite-micro)
target_compile_options(${COMPONENT_LIB} PRIVATE -O3)
