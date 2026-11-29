// Cucumber-JVM over the BDD scenarios of tests/scenarios/ (spec-kitty-events#199, #270, #284).
//
// tests/scenarios/jvm-runners.json names, for each Gradle project, its glue package and the scenario areas it runs; the
// contract check (scripts/ci/scenario_contract.py) reads the same file, so the two cannot disagree. A project that applies
// this plugin gets a `scenarios` task that reads its areas' feature files in place and runs the scenarios tagged @jvm or
// @jvm-only (neither @wip nor @manual) against its glue. It runs through Cucumber's own CLI, not a JUnit Platform engine, so Cucumber's
// engine never meets a module's JUnit platform. The JUnit XML report is the task output; the task fails when a scenario
// fails, a step is undefined or pending, or the number of scenarios that ran differs from what the @jvm/@jvm-only tags
// select (#286): `python3 scripts/ci/scenario_contract.py --jvm-count <project>`, the contract check's own parser
// (outline rows counted one each), so no count is kept by hand for two parallel PRs to bump to the same wrong value.
// A count can match while the scenarios differ, so the task also compares the set (#304): the `scenarioPickles` task
// writes `scenario_contract.py --jvm-pickles <project>`, each selected scenario as the JUnit XML names it (classname the
// Feature name, name the pickle's long name), and `scenarios` declares that file as an input and fails unless the
// report's <testcase> set equals it.
// `-Pscenarios.python=<exe>` names another interpreter (the script needs only the standard library). `check` depends
// on the task, so `verifyAll` and service-gate run it. Each module adds its own system properties to the task.
//
// Cucumber's CLI Main applies its arguments last (cucumber-core 7.20.1 Main.run builds them over the system properties,
// which are built over the environment, which is built over cucumber.properties), so the --tags, feature paths and
// --glue below win over any CUCUMBER_* variable or cucumber.* property. Settings the CLI does not pass, such as
// cucumber.execution.limit or cucumber.execution.dry-run, would still narrow the run: the task drops every cucumber
// environment variable before it starts (they are no declared input), and the count check fails any run they narrow.
plugins {
    java
}

val scenarioRoot: Directory = rootProject.layout.projectDirectory.dir("tests/scenarios")
val registryFile: RegularFile = scenarioRoot.file("jvm-runners.json")

@Suppress("UNCHECKED_CAST")
val runner: Map<String, Any> = run {
    val document = groovy.json.JsonSlurper().parseText(providers.fileContents(registryFile).asText.get()) as Map<String, Any>
    val runners = document["runners"] as List<Map<String, Any>>
    runners.singleOrNull { it["project"] == project.path }
        ?: throw GradleException("${project.path}: no single runner entry in ${registryFile.asFile}")
}
val glue = runner["glue"] as String
val contractScript: RegularFile = rootProject.layout.projectDirectory.file("scripts/ci/scenario_contract.py")

@Suppress("UNCHECKED_CAST")
val areas = runner["areas"] as List<String>

abstract class FeatureDirsArgument : CommandLineArgumentProvider {
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val features: ConfigurableFileCollection

    @get:Internal
    abstract val dirs: ListProperty<String>

    override fun asArguments(): Iterable<String> = dirs.get()
}

val python: String = providers.gradleProperty("scenarios.python").getOrElse("python3")
val expectedPickles: Provider<RegularFile> = layout.buildDirectory.file("scenarios/expected-pickles.json")
val areaFeatures = files(areas.map { area -> fileTree(scenarioRoot.dir(area)) { include("**/*.feature") } })

val scenarioPickles = tasks.register<Exec>("scenarioPickles") {
    group = "verification"
    description = "Writes the scenarios the `scenarios` task must report, as its JUnit XML names them (spec-kitty-events#304); " +
        "-Pscenarios.python=<exe> names the interpreter."
    val expected = expectedPickles
    commandLine(
        python,
        contractScript.asFile.absolutePath,
        "--features", scenarioRoot.asFile.absolutePath,
        "--jvm-runners", registryFile.asFile.absolutePath,
        "--jvm-pickles", project.path,
        "--output", expected.get().asFile.absolutePath,
    )
    inputs.files(areaFeatures).withPathSensitivity(PathSensitivity.RELATIVE).withPropertyName("features")
    inputs.file(registryFile).withPathSensitivity(PathSensitivity.RELATIVE).withPropertyName("runners")
    inputs.file(contractScript).withPathSensitivity(PathSensitivity.RELATIVE).withPropertyName("contractScript")
    outputs.file(expected).withPropertyName("expectedPickles")
}

val scenarios = tasks.register<JavaExec>("scenarios") {
    group = "verification"
    description = "Runs the @jvm and @jvm-only BDD scenarios of $areas with Cucumber-JVM (spec-kitty-events#270)."
    val report = layout.buildDirectory.file("test-results/scenarios/cucumber.xml")
    val ranAreas = areas.joinToString() // a plain value: doLast may not reach the script object
    // Plain values for doLast, which may not reach the script object (configuration cache).
    val expectedFile = expectedPickles.get().asFile // a plain value for doLast (configuration cache)
    val countCommand = listOf(
        python,
        contractScript.asFile.absolutePath,
        "--features", scenarioRoot.asFile.absolutePath,
        "--jvm-runners", registryFile.asFile.absolutePath,
        "--jvm-count", project.path,
    )
    classpath = sourceSets["test"].runtimeClasspath
    mainClass = "io.cucumber.core.cli.Main"
    systemProperty("cucumber.publish.quiet", "true")
    args(
        "--glue", glue,
        "--tags", "(@jvm or @jvm-only) and not @wip and not @manual",
        "--plugin", "summary",
        "--plugin", "junit:${report.get().asFile.absolutePath}",
        "--monochrome",
    )
    argumentProviders.add(objects.newInstance<FeatureDirsArgument>().apply {
        features.from(areaFeatures) // the same files scenarioPickles reads
        dirs.set(areas.map { scenarioRoot.dir(it).asFile.absolutePath })
    })
    inputs.file(registryFile).withPathSensitivity(PathSensitivity.RELATIVE).withPropertyName("runners")
    inputs.file(contractScript).withPathSensitivity(PathSensitivity.RELATIVE).withPropertyName("countScript")
    inputs.files(scenarioPickles).withPathSensitivity(PathSensitivity.RELATIVE).withPropertyName("expectedPickles")
    outputs.file(report).withPropertyName("report")
    doFirst {
        // CUCUMBER_FILTER_TAGS, cucumber.filter.tags and cucumber_filter_tags are all read from the environment (#286).
        val cucumberVariable = Regex("(?i)^cucumber[._]")
        (this as JavaExec).environment.keys.removeIf { cucumberVariable.containsMatchIn(it) }
    }
    doLast {
        val xml = report.get().asFile.readText()
        val suite = Regex("""<testsuite\b[^>]*>""").find(xml)?.value
            ?: throw GradleException("Cucumber wrote no <testsuite> to ${report.get().asFile}")
        fun count(name: String): Int = Regex("""\b$name="(\d+)"""").find(suite)?.groupValues?.get(1)?.toInt() ?: 0
        val ran = count("tests")
        val counter = try {
            ProcessBuilder(countCommand).redirectErrorStream(true).start()
        } catch (e: java.io.IOException) {
            throw GradleException("Cannot run ${countCommand.first()} for the scenario count (-Pscenarios.python=<exe>)", e)
        }
        val counted = counter.inputStream.bufferedReader().readText().trim()
        val expected = counted.toIntOrNull()?.takeIf { counter.waitFor() == 0 && it > 0 }
            ?: throw GradleException("${countCommand.joinToString(" ")} did not print a positive scenario count: $counted")
        // #304: the set first, so a missing or extra scenario is named, then the count (#286).
        // Each name pair is (classname, name); see junit_testcase_name in the script.
        @Suppress("UNCHECKED_CAST")
        val pickles = (groovy.json.JsonSlurper().parse(expectedFile) as Map<String, Any>)["pickles"] as List<Map<String, Any>>
        val wanted = pickles.associate { (it["classname"] as String to it["name"] as String) to "${it["uri"]}:${it["line"]}" }
        val factory = javax.xml.parsers.DocumentBuilderFactory.newInstance().apply {
            setFeature("http://apache.org/xml/features/disallow-doctype-decl", true)
            isXIncludeAware = false
            isExpandEntityReferences = false
        }
        val testcases = factory.newDocumentBuilder().parse(report.get().asFile).getElementsByTagName("testcase")
        val reported = (0 until testcases.length).map { index ->
            val element = testcases.item(index) as org.w3c.dom.Element
            element.getAttribute("classname") to element.getAttribute("name")
        }
        val missing = wanted.keys - reported.toSet()
        val unexpected = reported.toSet() - wanted.keys
        if (missing.isNotEmpty() || unexpected.isNotEmpty() || reported.size != wanted.size || wanted.size != pickles.size) {
            throw GradleException(
                "Cucumber-JVM: the scenarios that ran differ from those the @jvm tags select (scenario_contract.py --jvm-pickles):\n" +
                    missing.joinToString("") { "  not run: ${it.first} / ${it.second} (${wanted[it]})\n" } +
                    unexpected.joinToString("") { "  not expected: ${it.first} / ${it.second}\n" } +
                    "  ${reported.size} reported, ${wanted.size} expected; see ${report.get().asFile}",
            )
        }
        val notPassed = count("failures") + count("errors") + count("skipped")
        if (ran != expected || notPassed != 0) {
            throw GradleException(
                "Cucumber-JVM: $ran scenario(s) ran, $expected expected from the @jvm tags (scenario_contract.py --jvm-count), " +
                    "$notPassed not passed; see ${report.get().asFile}",
            )
        }
        logger.lifecycle(
            "Cucumber-JVM: $ran of $expected scenario(s) of $ranAreas passed (count and set of ${wanted.size} names asserted)",
        )
    }
}

tasks.named("check") { dependsOn(scenarios) }
