plugins {
    alias(libs.plugins.android.library)
    `maven-publish`
}

val pythonVersion = providers.gradleProperty("pythonVersion").get()
// `uv run python-mobile-tools build-android` creates both folders before it starts Gradle
val androidBuild = rootDir.resolve("../build/android")
val packagedPython = androidBuild.resolve("library")

group = "io.github.unofficialmohit"
version = providers.gradleProperty("libraryVersion").get()

android {
    namespace = "io.github.unofficialmohit.pythonmobile"
    compileSdk = 37
    ndkVersion = "28.2.13676358"

    defaultConfig {
        minSdk = 24 // what python.org compiles CPython for
        // otherwise every app would need this library's own compileSdk, which older versions of Android's plugin don't have
        aarMetadata { minCompileSdk = 24 }
        consumerProguardFiles("consumer-rules.pro")
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
        ndk { abiFilters += providers.gradleProperty("androidAbis").get().split(",") }
        externalNativeBuild {
            cmake {
                arguments(
                    "-DPYTHON_FOLDER=${androidBuild.resolve("Python-$pythonVersion")}",
                    "-DPYTHON_SERIES=${pythonVersion.substringBeforeLast('.')}",
                )
            }
        }
    }
    externalNativeBuild { cmake { path = file("src/main/cpp/CMakeLists.txt") } }
    publishing { singleVariant("release") { withSourcesJar(); withJavadocJar() } }
}

androidComponents {
    onVariants { variant ->
        variant.sources.jniLibs?.addStaticSourceDirectory(packagedPython.resolve("jniLibs").path)
        variant.sources.assets?.addStaticSourceDirectory(packagedPython.resolve("assets").path)
    }
}

kotlin {
    explicitApi()
    compilerOptions { allWarningsAsErrors = true }
}

dependencies {
    implementation(libs.coroutines.core)
    testImplementation(libs.junit)
    androidTestImplementation(libs.androidx.test.runner)
    androidTestImplementation(libs.androidx.test.junit)
}

publishing {
    repositories {
        maven {
            name = "build"
            url = uri(rootDir.resolve("../build/maven"))
        }
    }
    publications.register<MavenPublication>("release") {
        artifactId = "python-mobile"
        afterEvaluate { from(components["release"]) }
        pom {
            name = "python-mobile"
            description = "Python $pythonVersion inside your Android app."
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
