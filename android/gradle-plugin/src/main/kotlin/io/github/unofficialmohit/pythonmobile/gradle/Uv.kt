package io.github.unofficialmohit.pythonmobile.gradle

import java.io.File
import java.io.RandomAccessFile
import java.net.URI
import java.net.http.HttpClient
import java.net.http.HttpResponse.BodyHandlers
import java.net.http.HttpRequest
import java.security.MessageDigest
import java.time.Duration
import java.util.zip.ZipFile
import org.gradle.api.GradleException

/**
 * Downloads [uv](https://docs.astral.sh/uv/), a program that runs Python tools and brings Python along.
 *
 * It stays in [folder], which all projects on this computer share.
 */
internal class Uv(private val folder: File, private val versions: Versions = Versions.load()) {
    fun executable(): File {
        val name = if (computer().startsWith("windows")) "uv.exe" else "uv"
        val target = folder.resolve("uv-${versions.uv}/$name")
        if (target.isFile) return target
        folder.mkdirs()
        // several builds can run at the same time
        RandomAccessFile(folder.resolve("uv.lock"), "rw").use { file ->
            file.channel.lock().use { if (!target.isFile) install(name, target) }
        }
        return target
    }

    private fun install(name: String, target: File) {
        val (address, sha256) =
            versions.uvFile(computer())
                ?: throw GradleException("python-mobile can't add packages on this kind of computer: ${computer()}")
        val archive = folder.resolve("uv.zip")
        download(address, archive)
        val actual = MessageDigest.getInstance("SHA-256").digest(archive.readBytes()).toHexString()
        if (actual != sha256) {
            archive.delete()
            throw GradleException("$address isn't the expected file: its SHA-256 is $actual, not $sha256.")
        }
        // only a complete file gets the final name, so an interrupted build leaves nothing broken behind
        val partial = folder.resolve("$name.partial")
        ZipFile(archive).use { zip ->
            val entry = zip.entries().asSequence().single { it.name.endsWith("/scripts/$name") }
            zip.getInputStream(entry).use { input -> partial.outputStream().use(input::copyTo) }
        }
        archive.delete()
        partial.setExecutable(true)
        target.parentFile.mkdirs()
        if (!partial.renameTo(target)) throw GradleException("Can't create $target")
    }

    private fun download(address: String, target: File) {
        val request = HttpRequest.newBuilder(URI(address)).timeout(Duration.ofMinutes(5)).build()
        val status = HttpClient.newHttpClient().send(request, BodyHandlers.ofFile(target.toPath())).statusCode()
        if (status != 200) throw GradleException("Can't download $address: the server answered $status.")
    }

    internal companion object {
        /** This computer's system and processor, such as `macos-aarch64`. */
        fun computer(
            system: String = System.getProperty("os.name"),
            processor: String = System.getProperty("os.arch"),
        ): String {
            val name = system.lowercase()
            val short = if (name.startsWith("mac")) "macos" else name.substringBefore(' ')
            return "$short-${if (processor == "amd64") "x86_64" else processor}"
        }
    }
}
