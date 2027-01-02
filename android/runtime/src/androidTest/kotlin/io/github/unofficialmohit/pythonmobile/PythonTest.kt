package io.github.unofficialmohit.pythonmobile

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import java.io.File
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.cancel
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

/** The interpreter can start only once per process, so every test of every class shares this one. */
internal fun startPython() {
    val context = InstrumentationRegistry.getInstrumentation().targetContext
    val folder = File(context.cacheDir, "python-tests").apply { mkdirs() }
    folder.resolve("sample.py").writeText(
        """
        import sys
        def echo(value=None, **keywords): return keywords or value
        def fail(message): raise ValueError(message)
        def make(source): return eval(source)
        def loop():
            items = []; items.append(items); return items
        """.trimIndent(),
    )
    runBlocking { Python.start(context, PythonConfiguration(listOf(folder), mapOf("PM_TEST" to "on"))) }
}

@RunWith(AndroidJUnit4::class)
class PythonTest {
    private val context = InstrumentationRegistry.getInstrumentation().targetContext

    @Before
    fun start() = startPython()

    @Test
    fun valuesSurviveTheRoundTrip() {
        val values =
            listOf(
                null, true, false, 0, -1, Long.MAX_VALUE, Long.MIN_VALUE, 0.1, Double.POSITIVE_INFINITY,
                "", "ü 👩‍👩‍👧 \u0000 end", byteArrayOf(), byteArrayOf(0, -1, 0),
                emptyList<Any>(), listOf(1, listOf(null)), emptyMap<String, Any>(),
                mapOf("" to 1, "a\u0000b" to mapOf("ü" to true)),
            )
        for (value in values) assertEquals(PythonValue.of(value), call("sample", "echo", value))
    }

    @Test
    fun keywordsReachPython() {
        val result = runBlocking { Python.call("sample", "echo", keywords = mapOf("a" to 1, "b" to "two")) }
        assertEquals(PythonValue.of(mapOf("a" to 1, "b" to "two")), result)
    }

    @Test
    fun tuplesAndSetsBecomeArrays() {
        assertEquals(PythonValue.of(listOf(1, "a")), make("(1, 'a')"))
        assertEquals(PythonValue.of(listOf(1)), make("frozenset({1})"))
    }

    @Test
    fun exceptionKeepsTypeMessageAndTraceback() {
        val error = assertRaises("ValueError") { call("sample", "fail", "no ü") }
        assertEquals("no ü", error.description)
        assertEquals("ValueError: no ü", error.message)
        assertTrue(error.traceback, "in fail" in error.traceback)
    }

    @Test
    fun missingModuleAndFunction() {
        assertRaises("ModuleNotFoundError") { call("no_such_module", "f") }
        assertRaises("AttributeError") { call("sample", "no_such_function") }
    }

    @Test
    fun resultsWithoutKotlinType() {
        for (source in listOf("object()", "{1: 2}")) {
            assertThrows(PythonException.UnsupportedResult::class.java) { make(source) }
        }
        assertThrows(PythonException.UnsupportedResult::class.java) { call("sample", "loop") }
        assertRaises("OverflowError") { make("2 ** 64") }
    }

    @Test
    fun runKeepsNamesAndReportsErrors() {
        runBlocking { Python.run("counter = 41\ncounter += 1") }
        assertEquals(42L, make("sys.modules['__main__'].counter").intValue)
        assertRaises("SyntaxError") { runBlocking { Python.run("x = = 1") } }
    }

    @Test
    fun configurationReachesPython() {
        assertEquals("on", call("os", "getenv", "PM_TEST").stringValue)
    }

    @Test
    fun concurrentCallsAllUsePythonsMainThread() {
        val source = "__import__('threading').current_thread() is __import__('threading').main_thread()"
        val results = runBlocking { List(50) { async { Python.call("sample", "make", source) } }.awaitAll() }
        assertTrue(results.all { it.boolValue == true })
    }

    @Test
    fun repeatedCallsDoNotLeakObjects() {
        val argument = listOf("text", mapOf("key" to ByteArray(64)))
        val count = { call("sys", "getallocatedblocks").intValue ?: 0 }
        repeat(50) { call("sample", "echo", argument) }
        val before = count()
        repeat(2000) { call("sample", "echo", argument) }
        val growth = count() - before
        assertTrue("$growth more blocks", growth < 200)
    }

    @Test
    fun cancelledCoroutineDoesNotCallPython() {
        assertThrows(CancellationException::class.java) {
            runBlocking {
                cancel()
                Python.call("sample", "echo", 1)
            }
        }
    }

    @Test
    fun printWritesToTheSystemLog() {
        val text = "printed at ${System.nanoTime()}"
        runBlocking { Python.run("print('$text')") }
        val log = Runtime.getRuntime().exec(arrayOf("logcat", "-d", "-s", "python.stdout")).inputStream
        assertTrue(text in log.readBytes().decodeToString())
    }

    @Test
    fun updateReplacesTheRuntimeFilesOnce() {
        val root = File(context.cacheDir, "runtime-files").apply { deleteRecursively() }
        root.resolve("runtime-old/lib").mkdirs() // left by the version before
        root.resolve("runtime.partial/lib/broken").mkdirs() // left by an interrupted copy

        val files = RuntimeFiles(context, root)
        val folder = files.install().runtime
        files.cleanUp()
        val names = setOf("cacert.pem", "build-id", "lib", VersionedFolders.FINISHED, VersionedFolders.SAVED)
        assertEquals(names, folder.list()?.toSet())
        assertEquals(1, folder.resolve("lib").list()?.size)
        assertEquals(setOf(folder.name, "lock"), root.list()?.toSet())

        val copied = folder.resolve("cacert.pem").apply { setLastModified(0) }
        assertEquals(folder, RuntimeFiles(context, root).install().runtime)
        assertEquals("copied again", 0, copied.lastModified())
        root.deleteRecursively()
    }

    private fun call(module: String, function: String, vararg arguments: Any?) =
        runBlocking { Python.call(module, function, *arguments) }

    private fun make(source: String) = call("sample", "make", source)

    private fun assertRaises(type: String, body: () -> Unit): PythonException.Raised {
        val error = assertThrows(PythonException.Raised::class.java) { body() }
        assertEquals(type, error.type)
        return error
    }
}
