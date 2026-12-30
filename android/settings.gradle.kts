pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
    repositories {
        google()
        mavenCentral()
    }
}

rootProject.name = "python-mobile"
include(":runtime", ":python-mobile-gradle-plugin")
// the folder's name says what it is, and the project's name is the one of the published file
project(":python-mobile-gradle-plugin").projectDir = file("gradle-plugin")
