// The part of the CPython C API that the Swift and Kotlin layers need, without its macros.
//
// Rules for callers:
// - Except for pm_start and pm_library_path, call these only between pm_gil_acquire and pm_gil_release.
// - Functions that return a pm_object give the caller a new reference: release it with pm_object_release.
//   Those marked "borrowed" do not: the object lives as long as its container.
// - NULL or false means that a Python exception is pending: fetch it with pm_error_take.
#ifndef CPYTHON_RUNTIME_H
#define CPYTHON_RUNTIME_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/// A Python object.
typedef struct _object pm_object;

typedef enum {
  PM_KIND_NONE,
  PM_KIND_BOOL,
  PM_KIND_INT,
  PM_KIND_DOUBLE,
  PM_KIND_STRING,
  PM_KIND_BYTES,
  PM_KIND_SEQUENCE,  // list, tuple, set or frozenset
  PM_KIND_DICT,
  PM_KIND_OTHER,
} pm_kind;

typedef struct {
  char *type;
  char *message;
  char *traceback;
} pm_error;

// Interpreter

/// The path of the loaded Python library, or NULL.
const char *pm_library_path(void);

/// Starts the interpreter on the calling thread, which becomes Python's main thread. Call it once per process.
/// `executable` becomes sys.executable. On Android pass NULL: that is how Python sees that it runs inside an app, and
/// then `print` writes to the system log there. `use_system_log` does the same on iOS.
/// Returns NULL on success, otherwise a message to release with free().
char *pm_start(const char *home, const char *executable, bool use_system_log);

int pm_gil_acquire(void);
void pm_gil_release(int state);

/// Runs statements in the __main__ module.
bool pm_run(const char *source);

/// Imports `module` and calls its attribute `function`. `arguments` is a list, `keywords` a dict.
pm_object *pm_call(const char *module, const char *function, pm_object *arguments, pm_object *keywords);

// Errors

/// Moves the pending exception into `error` and clears it. Returns false when there is none.
bool pm_error_take(pm_error *error);
void pm_error_free(pm_error *error);

// Creating objects

pm_object *pm_none(void);
pm_object *pm_from_bool(bool value);
pm_object *pm_from_int(int64_t value);
pm_object *pm_from_double(double value);
pm_object *pm_from_string(const char *utf8, size_t length);
pm_object *pm_from_bytes(const void *bytes, size_t length);
pm_object *pm_list_new(void);
bool pm_list_append(pm_object *list, pm_object *item);
pm_object *pm_dict_new(void);
bool pm_dict_set(pm_object *dict, pm_object *key, pm_object *value);
void pm_object_release(pm_object *object);

// Reading objects

pm_kind pm_kind_of(pm_object *object);
/// The name of the object's type; borrowed.
const char *pm_type_name(pm_object *object);
bool pm_to_bool(pm_object *object);
/// Fails with OverflowError when the number needs more than 64 bits.
bool pm_to_int(pm_object *object, int64_t *value);
double pm_to_double(pm_object *object);
/// UTF-8 text; borrowed.
const char *pm_to_string(pm_object *object, size_t *length);
/// The content of bytes or a bytearray; borrowed.
const void *pm_to_bytes(pm_object *object, size_t *length);
/// A new list with the items of any sequence.
pm_object *pm_to_list(pm_object *sequence);
size_t pm_list_count(pm_object *list);
/// Borrowed.
pm_object *pm_list_get(pm_object *list, size_t index);
/// Steps through a dict; start with *position = 0. Key and value are borrowed. Returns false at the end.
bool pm_dict_next(pm_object *dict, ptrdiff_t *position, pm_object **key, pm_object **value);

#ifdef __cplusplus
}
#endif

#endif
