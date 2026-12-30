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
        }
    }
}
