package io.github.unofficialmohit.pythonmobile

/** Why a call into Python failed. */
public sealed class PythonException(message: String, cause: Throwable? = null) : Exception(message, cause) {
    /** [Python.start] has not been called. */
    public class NotStarted internal constructor() :
        PythonException("Python has not been started: call Python.start(context) first.")

    /** The interpreter could not start. */
    public class StartFailed internal constructor(reason: String, cause: Throwable? = null) :
        PythonException("Python could not start: $reason", cause)

    /** Python code raised an exception. */
    public class Raised internal constructor(
        /** The name of the exception's class, such as `ValueError` or `json.decoder.JSONDecodeError`. */
        public val type: String,
        /** What `str(exception)` returns. */
        public val description: String,
        /** The text that Python itself would print. */
        public val traceback: String,
    ) : PythonException(if (description.isEmpty()) type else "$type: $description")

    /** The result holds something that has no Kotlin counterpart. */
    public class UnsupportedResult internal constructor(reason: String) :
        PythonException("The Python result can't be converted: $reason")
}
