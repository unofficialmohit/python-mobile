package io.github.unofficialmohit.pythonmobile

import android.content.Context
import android.provider.Settings
import io.github.unofficialmohit.pythonmobile.VersionedFolders.Content
import java.io.File
import java.io.FileOutputStream
import java.io.InputStream
import java.util.zip.ZipInputStream

/**
 * Copies the files that Python can't read from inside the APK to the app's storage, once per version.
 *
 * They go to a folder that Android leaves out of backups, because the app can always create them again.
 */
internal class RuntimeFiles(
    private val context: Context,
    root: File = File(context.noBackupFilesDir, "python-mobile"),
) {
    /** Where the files are. */
    class Installed(
        /** The folder with the standard library in `lib/`, and `cacert.pem`. */
        val runtime: File,
        /** The folder with the packages that the Gradle plugin added, or null when there are none. */
        val packages: File?,
        /** The app's own Python modules from `assets/python`, or null when it has none or doesn't want them. */
        val appModules: File?,
    )

    private val folders = VersionedFolders(root, boot = { boot }, sync = NativeRuntime::syncFiles)

    /** How often the phone was started, or null if it doesn't say. */
    private val boot by lazy {
        Settings.Global.getString(context.contentResolver, Settings.Global.BOOT_COUNT)?.ifEmpty { null }
    }

    private val runtime by lazy {
        Content("runtime", buildId(ASSETS)) { target ->
            context.assets.list(ASSETS).orEmpty().map { name ->
                // Python looks for its zip in lib/
                val folder = if (name.endsWith(".zip")) target.resolve("lib") else target
                ({ copy("$ASSETS/$name", folder.resolve(name)) })
            }
        }
    }

    private val packages by lazy {
        if (!exists(PACKAGES)) return@lazy null
        Content("packages", buildId(PACKAGES)) { target ->
            val archives = context.assets.list(PACKAGES).orEmpty().filter { it.endsWith(".zip") }
            archives.map { name -> ({ unpack("$PACKAGES/$name", target) }) }
        }
    }

    private val appModules by lazy {
        if (!exists(APP_MODULES)) return@lazy null
        val updated = context.packageManager.getPackageInfo(context.packageName, 0).lastUpdateTime
        Content("app", updated.toString()) { target -> listOf { copyAll(APP_MODULES, target) } }
    }

    /** Returns all files, and copies the ones of a new version first. */
    fun install(withAppModules: Boolean = true): Installed {
        val modules = appModules.takeIf { withAppModules }
        val contents = listOfNotNull(runtime, packages, modules)
        val installed = contents.zip(folders.install(contents)).toMap()
        return Installed(installed.getValue(runtime), packages?.let(installed::get), modules?.let(installed::get))
    }

    /** Finishes what Python needn't wait for: see [VersionedFolders.cleanUp]. */
    fun cleanUp() {
        folders.cleanUp(listOfNotNull(runtime, packages, appModules).map { it.folderName }.toSet())
    }

    private fun exists(folder: String): Boolean = !context.assets.list(folder).isNullOrEmpty()

    private fun buildId(folder: String): String =
        context.assets.open("$folder/build-id").use { it.readBytes().decodeToString() }

    private fun copyAll(asset: String, target: File) {
        val children = context.assets.list(asset).orEmpty()
        if (children.isEmpty()) copy(asset, target)
        for (child in children) copyAll("$asset/$child", target.resolve(child))
    }

    private fun copy(asset: String, target: File) {
        target.parentFile?.mkdirs()
        context.assets.open(asset).use { write(it, target, ByteArray(BUFFER_SIZE)) }
    }

    private fun unpack(archive: String, target: File) {
        val folders = mutableSetOf<File>()
        val buffer = ByteArray(BUFFER_SIZE) // one for thousands of small files
        ZipInputStream(context.assets.open(archive).buffered(BUFFER_SIZE)).use { zip ->
            for (entry in generateSequence(zip::getNextEntry)) {
                val file = target.resolve(entry.name)
                file.parentFile?.let { if (folders.add(it)) it.mkdirs() }
                write(zip, file, buffer)
            }
        }
    }

    private fun write(input: InputStream, target: File, buffer: ByteArray) {
        FileOutputStream(target).use { output ->
            while (true) {
                val count = input.read(buffer)
                if (count < 0) break
                output.write(buffer, 0, count)
            }
        }
    }

    private companion object {
        const val ASSETS = "python-mobile"
        const val PACKAGES = "python-mobile-packages"
        const val APP_MODULES = "python"
        const val BUFFER_SIZE = 1 shl 18
    }
}
