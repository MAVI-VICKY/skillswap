plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
}

android {
    namespace = "com.skillswap.app"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.skillswap.app"
        minSdk = 26
        targetSdk = 35
        versionCode = 1
        versionName = "1.0.0"

        // Pass -PAPI_URL=https://your-live-backend.onrender.com/ when building release bundles,
        // or edit the releaseUrl below directly before generating your signed APK / AAB.
        val releaseUrl = (project.findProperty("API_URL") as String?)
            ?: "https://skillswap-api-cbkt.onrender.com/"
        buildConfigField("String", "DEFAULT_API_URL", "\"$releaseUrl\"")
    }

    buildTypes {
        debug {
            // Points to local Flask backend on your PC when running inside Android Emulator.
            val debugUrl = (project.findProperty("DEBUG_API_URL") as String?)
                ?: "http://10.0.2.2:5000/"
            buildConfigField("String", "DEFAULT_API_URL", "\"$debugUrl\"")
        }
        release {
            isMinifyEnabled = false
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    buildFeatures {
        compose = true
        buildConfig = true
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.lifecycle.runtime.ktx)
    implementation(libs.androidx.activity.compose)
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.ui)
    implementation(libs.androidx.ui.graphics)
    implementation(libs.androidx.ui.tooling.preview)
    implementation(libs.androidx.material3)
    implementation(libs.androidx.material.icons.extended)
    implementation(libs.androidx.navigation.compose)
    implementation(libs.retrofit)
    implementation(libs.retrofit.gson)
    implementation(libs.okhttp.logging)
    implementation(libs.kotlinx.coroutines.android)
}
