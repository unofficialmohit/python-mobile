package io.github.unofficialmohit.pythonmobile.gradle

import org.gradle.api.GradleException
import org.gradle.kotlin.dsl.register
import org.gradle.testfixtures.ProjectBuilder
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class CopyPythonModulesTest {
    @get:Rule val folder = TemporaryFolder()

    private fun write(name: String) = folder.root.resolve(name).apply { parentFile.mkdirs() }.writeText(name)

    /** Copies `python` and `bridge.py`, and returns the paths of the files in the assets. */
    private fun copied(): Set<String> {
        val project = ProjectBuilder.builder().withProjectDir(folder.newFolder()).build()
        val sources = project.files(folder.root.resolve("python"), folder.root.resolve("bridge.py"))
        val task =
            project.tasks.register<CopyPythonModules>("copy") {
                modules.from(withoutExtras(sources))
                assets.set(folder.root.resolve("assets"))
            }
        task.get().copy()
        val assets = folder.root.resolve("assets")
        return assets.walk().filter { it.isFile }.map { it.relativeTo(assets).invariantSeparatorsPath }.toSet()
    }

    @Test
    fun `copies the modules and nothing else`() {
        for (file in listOf("shop.py", "site/page.html", "site/requirements.txt")) write("python/$file")
        for (extra in listOf("requirements.txt", "requirements-dev.txt", "pylock.android.toml")) write("python/$extra")
        for (extra in listOf(".env", ".git/config", "__pycache__/shop.cpython-315.pyc", "old.pyc")) write("python/$extra")
        write("bridge.py")
        val expected = setOf("python/shop.py", "python/site/page.html", "python/site/requirements.txt", "python/bridge.py")
        assertEquals(expected, copied())

        // a module that is gone must not stay in the app
        folder.root.resolve("python/shop.py").delete()
        assertEquals(expected - "python/shop.py", copied())
    }

    @Test
    fun `works without a folder`() {
        write("bridge.py")
        assertEquals(setOf("python/bridge.py"), copied())
    }

    @Test
    fun `names a folder that Android would leave out`() {
        write("python/site/_private/module.py")
        val error = assertThrows(GradleException::class.java) { copied() }
        assertTrue(error.message.orEmpty(), error.message.orEmpty().endsWith("site/_private"))
    }
}
