// Peanuts Native on aarch64 Linux (linux/host/CMakeLists.txt): the JNI names engine/peanuts/peanuts_services.c declares its Java entry points with
// (Java_dev_peanuts_Bridge_battery, and the online play entry points that return a jstring). There is no Java side on Linux: they are compiled and never
// called, the battery is read from the kernel's files.
#pragma once
#include <stdint.h>
typedef int32_t jint; typedef uint8_t jboolean; typedef void *jclass; typedef void *jobject; typedef struct JNINativeInterface_ *JNIEnv; typedef void *jstring;
struct JNINativeInterface_ { jstring (*NewStringUTF)(JNIEnv *, const char *); };   // the one member these entry points use
#define JNIEXPORT __attribute__((visibility("default")))
#define JNICALL
