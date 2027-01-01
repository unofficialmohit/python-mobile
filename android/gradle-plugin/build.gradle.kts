plugins {
    `kotlin-dsl`
    `maven-publish`
}

group = "io.github.unofficialmohit"
version = providers.gradleProperty("libraryVersion").get()

kotlin {
    explicitApi()
    compilerOptions { allWarningsAsErrors = true }
}

// Apps build with JDK 17, and Gradle refuses a plugin that was compiled for a newer JVM
java {
    sourceCompatibility = JavaVersion.VERSION_17
    targetCompatibility = JavaVersion.VERSION_17
    withSourcesJar() // Maven Central refuses a library without these
    withJavadocJar()
}

tasks.withType<JavaCompile>().configureEach { options.release = 17 }

tasks.withType<org.jetbrains.kotlin.gradle.tasks.KotlinCompile>().configureEach {
    compilerOptions.jvmTarget = org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17
}

val dependencyVersions =
    tasks.register<WriteProperties>("dependencyVersions") {
        val folder = "generated/dependencies/io/github/unofficialmohit/pythonmobile/gradle"
        destinationFile = layout.buildDirectory.file("$folder/dependencies.properties")
        property("coroutines", libs.coroutines.core.get().toString())
    }

sourceSets.main { resources.srcDir(files(layout.buildDirectory.dir("generated/dependencies")) { builtBy(dependencyVersions) }) }

dependencies {
    compileOnly(libs.android.gradle.api) // the app brings its own version
    testImplementation(libs.junit)
}

gradlePlugin {
    plugins.register("pythonMobile") {
        id = "io.github.unofficialmohit.python-mobile"
        implementationClass = "io.github.unofficialmohit.pythonmobile.gradle.PythonMobilePlugin"
        displayName = "python-mobile"
        description = "Adds Python, and packages from PyPI, to an Android app."
    }
}

publishing {
    repositories {
        maven {
            name = "build"
            url = uri(rootDir.resolve("../build/maven"))
        }
    }
    publications.withType<MavenPublication>().configureEach {
        pom {
            name = "python-mobile Gradle plugin"
            description = "Adds Python, and packages from PyPI, to an Android app."
            url = "https://github.com/unofficialmohit/python-mobile"
            licenses {
                license {
                    name = "MIT"
                    url = "https://opensource.org/license/mit"
                }
            }
            developers {
                developer {
                    id = "unofficialmohit"
                    name = "python-mobile contributors"
                    url = "https://github.com/unofficialmohit"
                }
            }
            scm {
                url = "https://github.com/unofficialmohit/python-mobile"
                connection = "scm:git:https://github.com/unofficialmohit/python-mobile.git"
            }
        }
    }
}
