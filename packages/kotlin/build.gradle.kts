import org.jetbrains.kotlin.gradle.dsl.JvmTarget
import org.jetbrains.kotlin.gradle.dsl.KotlinVersion

plugins {
    kotlin("jvm") version "2.3.21"
    id("org.jetbrains.dokka-javadoc") version "2.3.1"
    id("org.jlleitschuh.gradle.ktlint") version "15.0.0"
    id("ru.vyarus.animalsniffer") version "2.0.1"
    `maven-publish`
}

repositories {
    mavenCentral()
}

dependencies {
    // Android API level 21 signatures: the library must not use a JDK API
    // that old Android versions lack.
    signature("net.sf.androidscents.signature:android-api-level-21:5.0.1_r2@signature")

    testImplementation(kotlin("test-junit5"))
    testImplementation("org.junit.jupiter:junit-jupiter:5.14.1")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.14.1")
}

kotlin {
    explicitApi()
    // The library is the only runtime dependency of a consumer, so it is
    // pinned to an older standard library that newer ones replace.
    coreLibrariesVersion = "2.1.21"
    compilerOptions {
        jvmTarget.set(JvmTarget.JVM_1_8)
        languageVersion.set(KotlinVersion.KOTLIN_2_1)
        apiVersion.set(KotlinVersion.KOTLIN_2_1)
        allWarningsAsErrors.set(true)
        freeCompilerArgs.addAll("-Xjsr305=strict", "-Xjdk-release=1.8")
    }
}

java {
    withSourcesJar()
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(8)
    options.encoding = "UTF-8"
    options.compilerArgs.addAll(listOf("-Xlint:all", "-Xlint:-options", "-Werror"))
}

animalsniffer {
    sourceSets = listOf(project.sourceSets["main"])
}

dokka {
    // The documentation is built without fetching other sites' indexes.
    dokkaSourceSets.configureEach {
        enableJdkDocumentationLink.set(false)
        enableKotlinStdLibDocumentationLink.set(false)
        reportUndocumented.set(true)
        perPackageOption {
            matchingRegex.set(""".*\.generated""")
            suppress.set(true)
        }
    }
    dokkaPublications.configureEach {
        failOnWarning.set(true)
    }
}

ktlint {
    filter {
        exclude { it.file.path.contains("generated") }
    }
}

// A source set for this package's runner in the cross-package parity check;
// see tools/parity/README.md in the repository.
val parity =
    sourceSets.create("parity") {
        kotlin.srcDir("tools/parity/runner")
        compileClasspath += sourceSets["main"].output + configurations["compileClasspath"]
        runtimeClasspath += output + sourceSets["main"].output + configurations["runtimeClasspath"]
    }

tasks.register<JavaExec>("parity") {
    description = "Evaluates a parity corpus: -Pcorpus=FILE -Presults=FILE"
    group = "verification"
    classpath = parity.runtimeClasspath
    mainClass.set("ParityRunnerKt")
    args(
        providers.gradleProperty("corpus").orElse("corpus.jsonl").get(),
        providers.gradleProperty("results").orElse("kotlin.jsonl").get(),
    )
    workingDir = layout.projectDirectory.asFile
}

tasks.test {
    useJUnitPlatform()
    // -PtestJdk=8 runs the tests on that Java version.
    providers.gradleProperty("testJdk").orNull?.let { version ->
        javaLauncher.set(
            javaToolchains.launcherFor { languageVersion.set(JavaLanguageVersion.of(version.toInt())) },
        )
    }
    systemProperty("file.encoding", "UTF-8")
    testLogging {
        events("failed")
        showStandardStreams = false
    }
}

tasks.jar {
    manifest {
        attributes(
            "Implementation-Title" to "BibleIO References",
            "Implementation-Version" to project.version,
            "Automatic-Module-Name" to "io.github.m0ty.bibleio.references",
        )
    }
    from(layout.projectDirectory.file("LICENSE")) { into("META-INF") }
}

val javadocJar =
    tasks.register<Jar>("javadocJar") {
        archiveClassifier.set("javadoc")
        from(tasks.named("dokkaGeneratePublicationJavadoc"))
    }

tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}

publishing {
    publications {
        create<MavenPublication>("maven") {
            artifactId = "bible-io-references"
            from(components["java"])
            artifact(javadocJar)
            pom {
                name.set("BibleIO References")
                description.set(
                    "Parse, format, serialize and extract multilingual Bible references and passages.",
                )
                url.set("https://github.com/m0ty/bible-io-references/tree/main/packages/kotlin#readme")
                licenses {
                    license {
                        name.set("AGPL-3.0-only")
                        url.set("https://www.gnu.org/licenses/agpl-3.0.txt")
                    }
                }
                developers {
                    developer {
                        id.set("m0ty")
                        name.set("BibleIO contributors")
                        url.set("https://github.com/m0ty")
                    }
                }
                scm {
                    url.set("https://github.com/m0ty/bible-io-references")
                    connection.set("scm:git:https://github.com/m0ty/bible-io-references.git")
                    developerConnection.set("scm:git:ssh://git@github.com/m0ty/bible-io-references.git")
                }
            }
        }
    }
    repositories {
        // `./gradlew publishAllPublicationsToStagingRepository` writes the
        // Maven layout that a consumer or the Central Portal receives.
        maven {
            name = "staging"
            url = uri(layout.buildDirectory.dir("staging"))
        }
    }
}

// The files of a release, in the layout the Central Portal expects. The
// release workflow verifies this archive, then signs and uploads it.
tasks.register<Zip>("centralBundle") {
    dependsOn("publishAllPublicationsToStagingRepository")
    archiveFileName.set("central-bundle.zip")
    destinationDirectory.set(layout.buildDirectory.dir("central"))
    from(layout.buildDirectory.dir("staging")) {
        exclude("**/maven-metadata.xml*")
    }
}
