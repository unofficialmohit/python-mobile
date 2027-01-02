package io.github.unofficialmohit.pythonmobile

import android.app.Application
import android.content.Context
import java.util.concurrent.Executors
import kotlinx.coroutines.asCoroutineDispatcher
import kotlinx.coroutines.withContext

/**
 * The Python interpreter inside this app.
 *
 * ```kotlin
 * Python.start(context)
 * val title = Python.call("my_scraper", "fetch_title", "https://example.com")
 * println(title.stringValue ?: "no title")
 * ```
 *
 * All calls run one after another on a single background thread, which Python sees as its main thread. A call that
 * never returns, such as a server, blocks the ones after it: start those in a `threading.Thread` from Python.
 */
public object Python {
    internal const val STACK_SIZE = 16L shl 20 // Android's default of 1 MB is too small for deep Python recursion

    private val dispatcher =
        Executors.newSingleThreadExecutor { Thread(null, it, "python", STACK_SIZE) }.asCoroutineDispatcher()

    private var outcome: Result<Unit>? = null // used only on the Python thread, so it needs no lock

    /**
     * Starts the interpreter. Calling it again does nothing: the first configuration stays in use.
     *
     * Python can't be restarted in the same process, so a failed start fails the same way every time.
     *
     * @throws PythonException.StartFailed
     */
    public suspend fun start(context: Context, configuration: PythonConfiguration = PythonConfiguration()) {
        val application = context.applicationContext
        withContext(dispatcher) {
            val result = outcome ?: runCatching { startOnce(application, configuration) }.also { outcome = it }
            result.getOrThrow()
        }
    }

    private fun startOnce(application: Context, configuration: PythonConfiguration) {
        Interpreter.start(application, configuration)
        (application as? Application)?.registerActivityLifecycleCallbacks(AppEvents())
    }

    /**
     * Imports [module], calls its [function] and returns the result.
     *
     * [PythonValue.of] lists the types that [arguments] and [keywords] can have. Results can be `None`, numbers, text,
     * bytes, lists, tuples, sets and dictionaries with text keys. For anything else, convert it in Python first, for
     * example with `dataclasses.asdict`.
     *
     * @throws PythonException.Raised when the Python code raises
     */
    public suspend fun call(
        module: String,
        function: String,
        vararg arguments: Any?,
        keywords: Map<String, Any?> = emptyMap(),
    ): PythonValue {
        val values = arguments.map(PythonValue::of)
        val named = keywords.mapValues { PythonValue.of(it.value) }
        return perform { Interpreter.call(module, function, values, named) }
    }

    /** Runs statements in Python's `__main__` module. Names defined there stay available for later calls. */
    public suspend fun run(source: String) {
        perform { Interpreter.run(source) }
    }

    private suspend fun <Value> perform(body: () -> Value): Value =
        withContext(dispatcher) {
            val started = outcome ?: throw PythonException.NotStarted()
            started.getOrThrow()
            body()
        }
}
