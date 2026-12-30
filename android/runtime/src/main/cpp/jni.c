// The native methods of NativeRuntime.kt, each a thin wrapper around one function of CPythonRuntime.h.
//
// Python objects cross as jlong handles. Text crosses as UTF-8 byte arrays, because JNI's own string functions use a
// different encoding for emoji and NUL.

#include <jni.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#include "CPythonRuntime.h"

static pm_object *object(jlong handle) { return (pm_object *)(intptr_t)handle; }
static jlong handle(pm_object *object) { return (jlong)(intptr_t)object; }

/// A NUL-terminated copy, to release with free().
static char *copy_text(JNIEnv *env, jbyteArray bytes) {
  jsize length = (*env)->GetArrayLength(env, bytes);
  char *text = malloc((size_t)length + 1);
  if (text == NULL) (*env)->FatalError(env, "out of memory");
  (*env)->GetByteArrayRegion(env, bytes, 0, length, (jbyte *)text);
  text[length] = '\0';
  return text;
}

/// NULL when a Java exception is pending.
static jbyteArray new_bytes(JNIEnv *env, const void *bytes, size_t length) {
  jbyteArray array = (*env)->NewByteArray(env, (jsize)length);
  if (array != NULL) (*env)->SetByteArrayRegion(env, array, 0, (jsize)length, bytes);
  return array;
}

static jbyteArray new_text(JNIEnv *env, const char *text) { return new_bytes(env, text, strlen(text)); }

// Interpreter

static void sync_files(JNIEnv *env, jobject self) {
  (void)env, (void)self;
  sync();
}

static jbyteArray library_path(JNIEnv *env, jobject self) {
  (void)self;
  const char *path = pm_library_path();
  return path != NULL ? new_text(env, path) : NULL;
}

// What compiled Python packages need to reach Android. python_mobile/android.py gives it to them.
static JavaVM *java_vm;
static jobject connectivity_manager;

__attribute__((visibility("default"))) JavaVM *pm_java_vm(void) { return java_vm; }
__attribute__((visibility("default"))) jobject pm_connectivity_manager(void) { return connectivity_manager; }

static jbyteArray start(JNIEnv *env, jobject self, jbyteArray home, jobject manager) {
  (void)self;
  connectivity_manager = (*env)->NewGlobalRef(env, manager);
  char *home_text = copy_text(env, home);
  char *message = pm_start(home_text, NULL, false);
  free(home_text);
  if (message == NULL) return NULL;
  jbyteArray result = new_text(env, message);
  free(message);
  return result;
}

static jint acquire(JNIEnv *env, jobject self) {
  (void)env, (void)self;
  return pm_gil_acquire();
}

static void release(JNIEnv *env, jobject self, jint state) {
  (void)env, (void)self;
  pm_gil_release(state);
}

static jboolean run(JNIEnv *env, jobject self, jbyteArray source) {
  (void)self;
  char *text = copy_text(env, source);
  bool succeeded = pm_run(text);
  free(text);
  return succeeded;
}

static jlong call(JNIEnv *env, jobject self, jbyteArray module, jbyteArray function, jlong arguments, jlong keywords) {
  (void)self;
  char *module_name = copy_text(env, module);
  char *function_name = copy_text(env, function);
  pm_object *result = pm_call(module_name, function_name, object(arguments), object(keywords));
  free(function_name);
  free(module_name);
  return handle(result);
}

/// The type, message and traceback of the pending Python exception, or NULL when there is none.
static jobjectArray take_error(JNIEnv *env, jobject self) {
  (void)self;
  pm_error error;
  if (!pm_error_take(&error)) return NULL;
  const char *texts[] = {error.type, error.message, error.traceback};
  jobjectArray result = (*env)->NewObjectArray(env, 3, (*env)->FindClass(env, "[B"), NULL);
  for (jsize index = 0; result != NULL && index < 3; index++) {
    jbyteArray text = new_text(env, texts[index]);
    if (text == NULL) break;
    (*env)->SetObjectArrayElement(env, result, index, text);
  }
  pm_error_free(&error);
  return result;
}

// Creating objects

static jlong none(JNIEnv *env, jobject self) {
  (void)env, (void)self;
  return handle(pm_none());
}

static jlong from_boolean(JNIEnv *env, jobject self, jboolean value) {
  (void)env, (void)self;
  return handle(pm_from_bool(value));
}

static jlong from_long(JNIEnv *env, jobject self, jlong value) {
  (void)env, (void)self;
  return handle(pm_from_int(value));
}

static jlong from_double(JNIEnv *env, jobject self, jdouble value) {
  (void)env, (void)self;
  return handle(pm_from_double(value));
}

static jlong from_array(JNIEnv *env, jbyteArray array, bool is_text) {
  size_t length = (size_t)(*env)->GetArrayLength(env, array);
  jbyte *bytes = (*env)->GetByteArrayElements(env, array, NULL);
  if (bytes == NULL) return 0;
  pm_object *result = is_text ? pm_from_string((const char *)bytes, length) : pm_from_bytes(bytes, length);
  (*env)->ReleaseByteArrayElements(env, array, bytes, JNI_ABORT);
  return handle(result);
}

static jlong from_text(JNIEnv *env, jobject self, jbyteArray value) {
  (void)self;
  return from_array(env, value, true);
}

static jlong from_bytes(JNIEnv *env, jobject self, jbyteArray value) {
  (void)self;
  return from_array(env, value, false);
}

static jlong new_list(JNIEnv *env, jobject self) {
  (void)env, (void)self;
  return handle(pm_list_new());
}

static jboolean append(JNIEnv *env, jobject self, jlong list, jlong item) {
  (void)env, (void)self;
  return pm_list_append(object(list), object(item));
}

static jlong new_dict(JNIEnv *env, jobject self) {
  (void)env, (void)self;
  return handle(pm_dict_new());
}

static jboolean set(JNIEnv *env, jobject self, jlong dict, jlong key, jlong value) {
  (void)env, (void)self;
  return pm_dict_set(object(dict), object(key), object(value));
}

static void release_object(JNIEnv *env, jobject self, jlong value) {
  (void)env, (void)self;
  pm_object_release(object(value));
}

// Reading objects

static jint kind_of(JNIEnv *env, jobject self, jlong value) {
  (void)env, (void)self;
  return (jint)pm_kind_of(object(value));
}

static jbyteArray type_name(JNIEnv *env, jobject self, jlong value) {
  (void)self;
  return new_text(env, pm_type_name(object(value)));
}

static jboolean to_boolean(JNIEnv *env, jobject self, jlong value) {
  (void)env, (void)self;
  return pm_to_bool(object(value));
}

/// Writes the number to result[0].
static jboolean to_long(JNIEnv *env, jobject self, jlong value, jlongArray result) {
  (void)self;
  int64_t number = 0;
  if (!pm_to_int(object(value), &number)) return false;
  jlong converted = number;
  (*env)->SetLongArrayRegion(env, result, 0, 1, &converted);
  return true;
}

static jdouble to_double(JNIEnv *env, jobject self, jlong value) {
  (void)env, (void)self;
  return pm_to_double(object(value));
}

static jbyteArray to_text(JNIEnv *env, jobject self, jlong value) {
  (void)self;
  size_t length = 0;
  const char *text = pm_to_string(object(value), &length);
  return text != NULL ? new_bytes(env, text, length) : NULL;
}

static jbyteArray to_bytes(JNIEnv *env, jobject self, jlong value) {
  (void)self;
  size_t length = 0;
  const void *bytes = pm_to_bytes(object(value), &length);
  return new_bytes(env, bytes, length);
}

static jlong to_list(JNIEnv *env, jobject self, jlong value) {
  (void)env, (void)self;
  return handle(pm_to_list(object(value)));
}

static jint count(JNIEnv *env, jobject self, jlong list) {
  (void)env, (void)self;
  return (jint)pm_list_count(object(list));
}

static jlong get(JNIEnv *env, jobject self, jlong list, jint index) {
  (void)env, (void)self;
  return handle(pm_list_get(object(list), (size_t)index));
}

/// `cursor` holds the position, the key and the value. It starts with zeros.
static jboolean next(JNIEnv *env, jobject self, jlong dict, jlongArray cursor) {
  (void)self;
  jlong state[3];
  (*env)->GetLongArrayRegion(env, cursor, 0, 3, state);
  ptrdiff_t position = (ptrdiff_t)state[0];
  pm_object *key = NULL, *value = NULL;
  if (!pm_dict_next(object(dict), &position, &key, &value)) return false;
  state[0] = position, state[1] = handle(key), state[2] = handle(value);
  (*env)->SetLongArrayRegion(env, cursor, 0, 3, state);
  return true;
}

// Registering the methods checks at load time that both sides agree on their types.
static const JNINativeMethod METHODS[] = {
    {"libraryPath", "()[B", (void *)library_path},
    {"syncFiles", "()V", (void *)sync_files},
    {"start", "([BLjava/lang/Object;)[B", (void *)start},
    {"acquire", "()I", (void *)acquire},
    {"release", "(I)V", (void *)release},
    {"run", "([B)Z", (void *)run},
    {"call", "([B[BJJ)J", (void *)call},
    {"takeError", "()[[B", (void *)take_error},
    {"none", "()J", (void *)none},
    {"fromBoolean", "(Z)J", (void *)from_boolean},
    {"fromLong", "(J)J", (void *)from_long},
    {"fromDouble", "(D)J", (void *)from_double},
    {"fromText", "([B)J", (void *)from_text},
    {"fromBytes", "([B)J", (void *)from_bytes},
    {"newList", "()J", (void *)new_list},
    {"append", "(JJ)Z", (void *)append},
    {"newDict", "()J", (void *)new_dict},
    {"set", "(JJJ)Z", (void *)set},
    {"releaseObject", "(J)V", (void *)release_object},
    {"kindOf", "(J)I", (void *)kind_of},
    {"typeName", "(J)[B", (void *)type_name},
    {"toBoolean", "(J)Z", (void *)to_boolean},
    {"toLong", "(J[J)Z", (void *)to_long},
    {"toDouble", "(J)D", (void *)to_double},
    {"toText", "(J)[B", (void *)to_text},
    {"toBytes", "(J)[B", (void *)to_bytes},
    {"toList", "(J)J", (void *)to_list},
    {"count", "(J)I", (void *)count},
    {"get", "(JI)J", (void *)get},
    {"next", "(J[J)Z", (void *)next},
};

JNIEXPORT jint JNICALL JNI_OnLoad(JavaVM *vm, void *reserved) {
  (void)reserved;
  java_vm = vm;
  JNIEnv *env = NULL;
  if ((*vm)->GetEnv(vm, (void **)&env, JNI_VERSION_1_6) != JNI_OK) return JNI_ERR;
  jclass type = (*env)->FindClass(env, "io/github/unofficialmohit/pythonmobile/NativeRuntime");
  if (type == NULL) return JNI_ERR;
  jint count_of_methods = sizeof(METHODS) / sizeof(METHODS[0]);
  return (*env)->RegisterNatives(env, type, METHODS, count_of_methods) == JNI_OK ? JNI_VERSION_1_6 : JNI_ERR;
}
