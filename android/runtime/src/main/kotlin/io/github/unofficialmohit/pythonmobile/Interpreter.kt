package io.github.unofficialmohit.pythonmobile

import android.content.Context
import android.os.Process
import android.system.Os
import android.util.Log
import java.io.File
import java.io.IOException
import kotlin.concurrent.thread

/** Calls into the C runtime. Everything here must run on the Python thread, or [call] on that of [AppEvents]. */
internal object Interpreter {
    fun start(context: Context, configuration: PythonConfiguration) {
        try {
            System.loadLibrary("python_mobile")
        } catch (error: UnsatisfiedLinkError) {
            throw PythonException.StartFailed("this app has no Python library for the device's processor", error)
        }
        val files = RuntimeFiles(context)
        try {
            start(context, configuration, files)
        } finally {
            // also after a failure, which a lack of space may have caused
            cleanUp(files)
        }
    }

    private fun start(context: Context, configuration: PythonConfiguration, files: RuntimeFiles) {
        val installed = files.install(withAppModules = configuration.modulePaths == null)
        val home = installed.runtime
        setEnvironment(context, home.resolve("cacert.pem").path, installed.packages)
        val connectivityManager = context.getSystemService(Context.CONNECTIVITY_SERVICE)
        NativeRuntime.start(home.path.encodeToByteArray(), connectivityManager)?.let {
            throw PythonException.StartFailed(it.decodeToString())
        }

        val modulePaths = configuration.modulePaths ?: listOfNotNull(installed.appModules)
        val arguments = listOf(modulePaths, configuration.environment).map(PythonValue::of)
        call("python_mobile.startup", "configure", arguments, emptyMap())
    }

    /** Works in the background, because deleting thousands of files would delay Python. */
    private fun cleanUp(files: RuntimeFiles) {
        thread(name = "python-cleanup") {
            Process.setThreadPriority(Process.THREAD_PRIORITY_BACKGROUND)
            try {
                files.cleanUp()
            } catch (error: IOException) {
                Log.w("python-mobile", "Old files stay until the next start", error)
            } catch (error: PythonException) {
                Log.w("python-mobile", "Old files stay until the next start", error)
            }
        }
    }

    fun run(source: String) {
        withLock {
            if (!NativeRuntime.run(source.encodeToByteArray())) throw pendingError()
        }
    }

    fun call(
        module: String,
        function: String,
        arguments: List<PythonValue>,
        keywords: Map<String, PythonValue>,
    ): PythonValue =
        withLock {
            PythonObject.of(PythonValue(arguments)).use { list ->
                PythonObject.of(PythonValue(keywords)).use { dict ->
                    val names = arrayOf(module.encodeToByteArray(), function.encodeToByteArray())
                    PythonObject(NativeRuntime.call(names[0], names[1], list.handle, dict.handle)).use { it.value() }
                }
            }
        }

    /** The exception that made a native function return 0 or false. */
    fun pendingError(): PythonException {
        val (type, message, traceback) =
            NativeRuntime.takeError()?.map { it.decodeToString() }
                ?: listOf("SystemError", "Python failed without an exception", "")
        return PythonException.Raised(type, message, traceback)
    }

    /** Sets what Python and OpenSSL read from the environment. Android itself provides none of it. */
    private fun setEnvironment(context: Context, certificates: String, packages: File?) {
        val library = NativeRuntime.libraryPath() ?: throw PythonException.StartFailed("its library has no path")
        // read by python_mobile.native_modules
        Os.setenv("PYTHON_MOBILE_LIBRARIES", library.decodeToString().substringBeforeLast('/'), true)
        // read by python_mobile.paths
        Os.setenv("PYTHON_MOBILE_PACKAGES", packages?.path.orEmpty(), true)
        Os.setenv("HOME", context.filesDir.path, true)
        Os.setenv("TMPDIR", context.cacheDir.path, true)
        Os.setenv("SSL_CERT_FILE", certificates, true)
    }

    private inline fun <Result> withLock(body: () -> Result): Result {
        val state = NativeRuntime.acquire()
        try {
            return body()
        } finally {
            NativeRuntime.release(state)
        }
    }
}
