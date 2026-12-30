plugins {
    id("com.android.application") version "9.2.1"
    id("io.github.unofficialmohit.python-mobile")
}

android {
    namespace = "io.github.unofficialmohit.pythonmobile.example"
    compileSdk = 37

    defaultConfig {
        applicationId = "io.github.unofficialmohit.pythonmobile.example"
        minSdk = 24
        targetSdk = 37
        versionCode = 1
        versionName = "1.0"
        ndk { abiFilters += listOf("arm64-v8a", "x86_64") } // the ones that Python runs on
    }
    buildTypes {
        release {
            // the library must also work after R8 has renamed and removed code
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"))
            signingConfig = signingConfigs.getByName("debug")
        }
    }
}

dependencies {
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.11.0")
}
