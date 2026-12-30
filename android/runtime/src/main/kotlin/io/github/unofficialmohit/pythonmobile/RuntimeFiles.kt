package io.github.unofficialmohit.pythonmobile

import android.content.Context
import java.io.File
import java.io.FileOutputStream
import java.io.RandomAccessFile
import java.util.zip.ZipInputStream

/**
 * Copies the files that Python can't read from inside the APK to the app's storage, once per version.
 *
 * They go to a folder that Android leaves out of backups, because the app can always create them again.
 */
internal class RuntimeFiles(
    private val context: Context,
    private val root: File = File(context.noBackupFilesDir, "python-mobile"),
) {
    /** The folder with the standard library in `lib/`, and `cacert.pem`. */
    fun runtime(): File {
        return install("runtime", buildId(ASSETS)) { target ->
            for (name in context.assets.list(ASSETS).orEmpty()) {
                // Python looks for its zip in lib/
                val folder = if (name.endsWith(".zip")) target.resolve("lib") else target
                copy("$ASSETS/$name", folder.resolve(name))
            }
        }
    }

    /** The folder with the packages that the Gradle plugin added, or null when there are none. */
    fun packages(): File? {
        if (context.assets.list(PACKAGES).isNullOrEmpty()) {
            // an earlier version of the app may have had some
            removeOldVersions("packages", null)
            return null
        }
        return install("packages", buildId(PACKAGES)) { unpack("$PACKAGES/site-packages.zip", it) }
    }

    /** The app's own Python modules from `assets/python`, or null when it has none. */
    fun appModules(): File? {
        if (context.assets.list(APP_MODULES).isNullOrEmpty()) return null
        val updated = context.packageManager.getPackageInfo(context.packageName, 0).lastUpdateTime
        return install("app", updated.toString()) { copyAll(APP_MODULES, it) }
    }

    private fun buildId(folder: String): String =
        context.assets.open("$folder/build-id").use { it.readBytes().decodeToString() }

    /** Returns the folder for this version, and creates it when this is the version's first start. */
    private fun install(name: String, version: String, fill: (File) -> Unit): File {
        val target = root.resolve("$name-$version")
        if (target.isDirectory) return target
        root.mkdirs()
        // an app can have several processes, and each can start its own Python
        RandomAccessFile(root.resolve("lock"), "rw").use { file ->
            file.channel.lock().use {
                if (!target.isDirectory) {
                    // only a finished folder gets the final name, so an interrupted copy is never used
                    val partial = root.resolve("$name.partial")
                    partial.deleteRecursively()
                    fill(partial)
                    // otherwise a crash of the phone could leave a finished folder with empty files
                    NativeRuntime.syncFiles()
                    if (!partial.renameTo(target)) throw PythonException.StartFailed("can't create $target")
                    removeOldVersions(name, target)
                }
            }
        }
        return target
    }

    private fun removeOldVersions(name: String, current: File?) {
        for (folder in root.listFiles().orEmpty()) {
            if (folder.name.substringBeforeLast('-') == name && folder != current) folder.deleteRecursively()
        }
    }

    private fun copyAll(asset: String, target: File) {
        val children = context.assets.list(asset).orEmpty()
        if (children.isEmpty()) copy(asset, target)
        for (child in children) copyAll("$asset/$child", target.resolve(child))
    }

    private fun copy(asset: String, target: File) {
        target.parentFile?.mkdirs()
        context.assets.open(asset).use { input ->
            FileOutputStream(target).use { input.copyTo(it, BUFFER_SIZE) }
        }
    }

    private fun unpack(archive: String, target: File) {
        val folders = mutableSetOf<File>()
        ZipInputStream(context.assets.open(archive).buffered(BUFFER_SIZE)).use { zip ->
            for (entry in generateSequence(zip::getNextEntry)) {
                val file = target.resolve(entry.name)
                file.parentFile?.let { if (folders.add(it)) it.mkdirs() }
                FileOutputStream(file).use { zip.copyTo(it) }
            }
        }
    }

    private companion object {
        const val ASSETS = "python-mobile"
        const val PACKAGES = "python-mobile-packages"
        const val APP_MODULES = "python"
        const val BUFFER_SIZE = 1 shl 20
    }
}
