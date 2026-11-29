// Step expressions the jvm reader refuses (UNSUPPORTED_EXPRESSION), one per line below.
package fixtures;

public class Steps {
    private static final String TEXT = "a constant";

    @Given("a " + "concatenation")
    public void concatenated() {}

    @Given(TEXT)
    public void constant() {}

    @Given("""
        a text block""")
    public void textBlock() {}

    @Given("a custom {color}")
    public void customParameterType(Color color) {}

    @Given("^an unbalanced (regex$")
    public void badRegex() {}

    @Given("an unclosed { brace")
    public void unclosedBrace() {}

    @Given("an alternation of {int}/{float}")
    public void parameterInAlternation(int a) {}

    // #306: regexes Python compiles and java.util.regex refuses (Cucumber 17.1.0 at glue load)
    @Given("^I have {int} cukes$")
    public void anchoredCucumberExpression(int cukes) {}

    @Given("/a{,3}/")
    public void pythonOnlyQuantifier() {}

    @Given("^(?P<name>a)$")
    public void pythonNamedGroup() {}

    @Given("^a(?#comment)$")
    public void pythonComment() {}
}
