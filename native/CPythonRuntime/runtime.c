#if __has_include(<Python/Python.h>)
#include <Python/Python.h>
#else
#include <Python.h>
#endif

#include <dlfcn.h>
#include <stdlib.h>
#include <string.h>

#include "CPythonRuntime.h"

static char *copy_text(const char *text) { return strdup(text != NULL ? text : ""); }

// Interpreter

const char *pm_library_path(void) {
  Dl_info info;
  return dladdr((const void *)&Py_InitializeFromConfig, &info) != 0 ? info.dli_fname : NULL;
}

static PyStatus initialize(PyConfig *config, const char *home, const char *executable, bool use_system_log) {
  config->write_bytecode = 0;  // an app bundle is read-only
  config->buffered_stdio = 0;
  // Also makes Python ignore SIGPIPE: without that, writing to a closed connection ends the whole app.
  config->install_signal_handlers = 1;
#ifdef __APPLE__
  config->use_system_logger = use_system_log ? 1 : 0;
#else
  (void)use_system_log;
#endif
  PyStatus status = PyConfig_SetBytesString(config, &config->home, home);
  if (PyStatus_Exception(status)) return status;
  if (executable != NULL) {
    status = PyConfig_SetBytesString(config, &config->executable, executable);
    if (PyStatus_Exception(status)) return status;
  }
  return Py_InitializeFromConfig(config);
}

char *pm_start(const char *home, const char *executable, bool use_system_log) {
  PyPreConfig preconfig;
  PyPreConfig_InitIsolatedConfig(&preconfig);
  preconfig.utf8_mode = 1;
  PyStatus status = Py_PreInitialize(&preconfig);
  if (PyStatus_Exception(status)) return copy_text(status.err_msg);

  PyConfig config;
  PyConfig_InitIsolatedConfig(&config);
  status = initialize(&config, home, executable, use_system_log);
  PyConfig_Clear(&config);
  if (PyStatus_Exception(status)) return copy_text(status.err_msg);

  PyEval_SaveThread();  // from here on, every call takes the lock with pm_gil_acquire
  return NULL;
}

int pm_gil_acquire(void) { return (int)PyGILState_Ensure(); }

void pm_gil_release(int state) { PyGILState_Release((PyGILState_STATE)state); }

bool pm_run(const char *source) {
  PyObject *main_module = PyImport_AddModuleRef("__main__");
  if (main_module == NULL) return false;
  PyObject *globals = PyModule_GetDict(main_module);  // borrowed
  PyObject *result = PyRun_String(source, Py_file_input, globals, globals);
  Py_DECREF(main_module);
  Py_XDECREF(result);
  return result != NULL;
}

pm_object *pm_call(const char *module_name, const char *function_name, pm_object *arguments, pm_object *keywords) {
  PyObject *module = NULL, *function = NULL, *tuple = NULL, *result = NULL;
  if ((module = PyImport_ImportModule(module_name)) == NULL) goto done;
  if ((function = PyObject_GetAttrString(module, function_name)) == NULL) goto done;
  if ((tuple = PyList_AsTuple(arguments)) == NULL) goto done;
  result = PyObject_Call(function, tuple, keywords);
done:
  Py_XDECREF(tuple);
  Py_XDECREF(function);
  Py_XDECREF(module);
  return result;
}

// Errors

bool pm_error_take(pm_error *error) {
  PyObject *exception = PyErr_GetRaisedException();
  if (exception == NULL) return false;

  const char *type = NULL, *message = NULL, *traceback = NULL;
  PyObject *description = NULL;
  PyObject *module = PyImport_ImportModule("python_mobile.errors");
  if (module != NULL) {
    description = PyObject_CallMethod(module, "describe", "(O)", exception);
    if (description != NULL) PyArg_ParseTuple(description, "sss", &type, &message, &traceback);
  }
  PyErr_Clear();  // failing to describe an exception must not replace it
  error->type = copy_text(type != NULL ? type : Py_TYPE(exception)->tp_name);
  error->message = copy_text(message);
  error->traceback = copy_text(traceback);
  Py_XDECREF(description);
  Py_XDECREF(module);
  Py_DECREF(exception);
  return true;
}

void pm_error_free(pm_error *error) {
  free(error->type);
  free(error->message);
  free(error->traceback);
  *error = (pm_error){NULL, NULL, NULL};
}

// Creating objects

pm_object *pm_none(void) { return Py_NewRef(Py_None); }
pm_object *pm_from_bool(bool value) { return PyBool_FromLong(value); }
pm_object *pm_from_int(int64_t value) { return PyLong_FromLongLong(value); }
pm_object *pm_from_double(double value) { return PyFloat_FromDouble(value); }

pm_object *pm_from_string(const char *utf8, size_t length) {
  return PyUnicode_FromStringAndSize(utf8, (Py_ssize_t)length);
}

pm_object *pm_from_bytes(const void *bytes, size_t length) {
  return PyBytes_FromStringAndSize(bytes, (Py_ssize_t)length);
}

pm_object *pm_list_new(void) { return PyList_New(0); }
bool pm_list_append(pm_object *list, pm_object *item) { return PyList_Append(list, item) == 0; }
pm_object *pm_dict_new(void) { return PyDict_New(); }

bool pm_dict_set(pm_object *dict, pm_object *key, pm_object *value) {
  return PyDict_SetItem(dict, key, value) == 0;
}

void pm_object_release(pm_object *object) { Py_XDECREF(object); }

// Reading objects

pm_kind pm_kind_of(pm_object *object) {
  if (object == Py_None) return PM_KIND_NONE;
  if (PyBool_Check(object)) return PM_KIND_BOOL;  // before int: bool is a kind of int
  if (PyLong_Check(object)) return PM_KIND_INT;
  if (PyFloat_Check(object)) return PM_KIND_DOUBLE;
  if (PyUnicode_Check(object)) return PM_KIND_STRING;
  if (PyBytes_Check(object) || PyByteArray_Check(object)) return PM_KIND_BYTES;
  if (PyList_Check(object) || PyTuple_Check(object) || PyAnySet_Check(object)) return PM_KIND_SEQUENCE;
  if (PyDict_Check(object)) return PM_KIND_DICT;
  return PM_KIND_OTHER;
}

const char *pm_type_name(pm_object *object) { return Py_TYPE(object)->tp_name; }
bool pm_to_bool(pm_object *object) { return object == Py_True; }

bool pm_to_int(pm_object *object, int64_t *value) {
  *value = PyLong_AsLongLong(object);
  return !(*value == -1 && PyErr_Occurred());
}

double pm_to_double(pm_object *object) { return PyFloat_AS_DOUBLE(object); }

const char *pm_to_string(pm_object *object, size_t *length) {
  Py_ssize_t size = 0;
  const char *text = PyUnicode_AsUTF8AndSize(object, &size);
  *length = (size_t)size;
  return text;
}

const void *pm_to_bytes(pm_object *object, size_t *length) {
  if (PyByteArray_Check(object)) {
    *length = (size_t)PyByteArray_GET_SIZE(object);
    return PyByteArray_AS_STRING(object);
  }
  *length = (size_t)PyBytes_GET_SIZE(object);
  return PyBytes_AS_STRING(object);
}

pm_object *pm_to_list(pm_object *sequence) { return PySequence_List(sequence); }
size_t pm_list_count(pm_object *list) { return (size_t)PyList_GET_SIZE(list); }
pm_object *pm_list_get(pm_object *list, size_t index) { return PyList_GET_ITEM(list, (Py_ssize_t)index); }

bool pm_dict_next(pm_object *dict, ptrdiff_t *position, pm_object **key, pm_object **value) {
  Py_ssize_t next = *position;
  int found = PyDict_Next(dict, &next, key, value);
  *position = next;
  return found != 0;
}
