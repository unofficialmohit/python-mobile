pluginManagement {
    repositories {
        // where `python-mobile-tools build-android` puts its files; an app outside this repository doesn't need it
        exclusiveContent {
            forRepository { maven(rootDir.resolve("../../build/maven")) }
            filter { includeGroupAndSubgroups("io.github.unofficialmohit") }
        }
        google()
        mavenCentral()
        gradlePluginPortal()
    }
    plugins { id("io.github.unofficialmohit.python-mobile") version providers.gradleProperty("libraryVersion").get() }
}

dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
    repositories {
        google()
        mavenCentral()
        exclusiveContent { // the same
            forRepository { maven(rootDir.resolve("../../build/maven")) }
            filter { includeGroup("io.github.unofficialmohit") }
        }
    }
}

rootProject.name = "python-mobile-example"
include(":app")
