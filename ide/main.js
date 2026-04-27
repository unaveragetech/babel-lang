const examples = {
    hello: {
        label: "Hello",
        code: `PRINT "Hello, World!"`
    },
    functions: {
        label: "Functions",
        code: `DEFINE add_numbers(a: int, b: int) -> int
    RETURN a + b
END FUNCTION

SET total TO CALL add_numbers WITH 5 AND 3
PRINT "The sum is: " + total`
    },
    fibonacci: {
        label: "Recursion",
        code: `DEFINE fibonacci(n: int) -> int
    IF n <= 1
        RETURN n
    ELSE
        RETURN CALL fibonacci WITH n - 1 + CALL fibonacci WITH n - 2
    END IF
END FUNCTION

SET num TO 8
PRINT "Fibonacci of " + num + " is: " + CALL fibonacci WITH num`
    },
    range: {
        label: "Range Loop",
        code: `SET total TO 0
FOR n IN RANGE 1 TO 5
    IF n = 2
        CONTINUE
    END IF
    IF n = 5
        BREAK
    END IF
    ADD n TO total
END FOR

PRINT "Total: " + total`
    },
    lists: {
        label: "Lists",
        code: `SET numbers TO [1, 2, 3]
APPEND 4 TO numbers
SET numbers[1] TO 20

PRINT "Numbers: " + numbers
PRINT "Second: " + numbers[1]
PRINT "Length: " + LENGTH OF numbers`
    },
    branches: {
        label: "Branches",
        code: `SET score TO 91

IF score >= 90
    PRINT "Grade: A"
ELSE IF score >= 80
    PRINT "Grade: B"
ELSE
    PRINT "Keep practicing"
END IF`
    },
    standaloneCall: {
        label: "Call Statement",
        code: `DEFINE announce(message: string) -> void
    PRINT "Babel says: " + message
END FUNCTION

CALL announce WITH "write once, translate everywhere"`
    }
};

const languageLabels = {
    python: "Python",
    js: "JavaScript",
    ts: "TypeScript",
    java: "Java",
    rust: "Rust",
    c: "C",
    cpp: "C++"
};

const sourceEditor = document.getElementById("source-editor");
const targetLang = document.getElementById("target-lang");
const runButton = document.getElementById("run-button");
const statusLine = document.getElementById("status");
const compiledCode = document.getElementById("compiled-code");
const executionOutput = document.getElementById("execution-output");
const diagnosticsOutput = document.getElementById("diagnostics-output");
const compiledLabel = document.getElementById("compiled-label");
const exampleList = document.getElementById("example-list");

function setStatus(message, state = "ready") {
    statusLine.textContent = message;
    statusLine.dataset.state = state;
}

function loadExample(key) {
    sourceEditor.value = examples[key].code;
    document.querySelectorAll(".example-list button").forEach((button) => {
        button.classList.toggle("active", button.dataset.example === key);
    });
    setStatus(`Loaded ${examples[key].label}`);
}

function renderExamples() {
    exampleList.innerHTML = "";
    Object.entries(examples).forEach(([key, example]) => {
        const button = document.createElement("button");
        button.type = "button";
        button.dataset.example = key;
        button.textContent = example.label;
        button.addEventListener("click", () => loadExample(key));
        exampleList.appendChild(button);
    });
}

function showTab(name) {
    document.querySelectorAll(".tab").forEach((tab) => {
        tab.classList.toggle("active", tab.dataset.tab === name);
    });
    document.querySelectorAll(".tab-panel").forEach((panel) => {
        panel.classList.toggle("active", panel.id === `${name}-tab`);
    });
}

async function compileAndRun() {
    const bblText = sourceEditor.value.trim();
    const lang = targetLang.value;
    if (!bblText) {
        setStatus("Add some Babel source first", "error");
        return;
    }

    setStatus("Compiling...", "busy");
    runButton.disabled = true;
    compiledLabel.textContent = languageLabels[lang];
    compiledCode.textContent = "";
    executionOutput.textContent = "";
    diagnosticsOutput.textContent = "Checking...";

    try {
        const response = await fetch("/run_interpreter", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({bblText, lang})
        });
        if (!response.ok) {
            throw new Error(`Backend returned ${response.status}`);
        }
        const data = await response.json();
        compiledCode.textContent = data.compiledCode || "";
        executionOutput.textContent = data.executionOutput || "(no output)";
        diagnosticsOutput.textContent = data.diagnostics && data.diagnostics.length
            ? data.diagnostics.join("\n")
            : "No problems detected.";
        setStatus(data.status === "ok" ? "Run complete" : "Run failed", data.status === "ok" ? "ready" : "error");
        showTab(data.diagnostics && data.diagnostics.length ? "diagnostics" : "compiled");
    } catch (error) {
        setStatus("Backend unavailable", "error");
        executionOutput.textContent = [
            "Could not reach the Babel IDE backend.",
            "Start it with: python ide/backend_server.py",
            "",
            String(error)
        ].join("\n");
        showTab("output");
    } finally {
        runButton.disabled = false;
    }
}

document.querySelectorAll(".tab").forEach((tab) => {
    tab.addEventListener("click", () => showTab(tab.dataset.tab));
});

targetLang.addEventListener("change", () => {
    compiledLabel.textContent = languageLabels[targetLang.value];
});

runButton.addEventListener("click", compileAndRun);

renderExamples();
loadExample("functions");
