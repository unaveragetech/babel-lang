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
    PRINT "Unilingua says: " + message
END FUNCTION

CALL announce WITH "write once, translate everywhere"`
    },
    classes: {
        label: "Classes",
        code: `CLASS Counter
    DEFINE init(self, seed: int) -> void
        SET self.value TO seed
    END FUNCTION

    DEFINE inc(self, delta: int) -> int
        SET self.value TO self.value + delta
        RETURN self.value
    END FUNCTION
END CLASS

SET c TO NEW Counter WITH 10
PRINT "Counter=" + CALL c.inc WITH 5`
    },
    memory: {
        label: "Memory Helpers",
        code: `SET buf TO CALL MEM_NEW WITH 4
CALL MEM_SET WITH buf AND 0 AND 11
CALL MEM_SET WITH buf AND 1 AND 29

PRINT "len=" + CALL MEM_LEN WITH buf
PRINT "v1=" + CALL MEM_GET WITH buf AND 1`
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

const playgroundTemplates = [
    {
        id: "bbl-set",
        label: "Unilingua · SET",
        lang: "unilingua",
        template: "SET {{name}} TO {{value}}",
        defaults: {name: "x", value: "10"}
    },
    {
        id: "bbl-call",
        label: "Unilingua · CALL",
        lang: "unilingua",
        template: "SET {{target}} TO CALL {{fn}} WITH {{arg}}",
        defaults: {target: "result", fn: "double", arg: "x"}
    },
    {
        id: "bbl-print",
        label: "Unilingua · PRINT",
        lang: "unilingua",
        template: "PRINT {{message}}",
        defaults: {message: '"done"'}
    },
    {
        id: "py-step",
        label: "Python Step",
        lang: "python",
        template: "value = {{value}}\nprint(value)",
        defaults: {value: "42"}
    },
    {
        id: "js-step",
        label: "JavaScript Step",
        lang: "javascript",
        template: "const value = {{value}};\nconsole.log(value);",
        defaults: {value: "42"}
    },
    {
        id: "ts-step",
        label: "TypeScript Step",
        lang: "typescript",
        template: "const value: number = {{value}};\nconsole.log(value);",
        defaults: {value: "42"}
    }
];

let playgroundSeries = [];
let draggingTemplateId = null;
let draggingSeriesIndex = null;

const sourceEditor = document.getElementById("source-editor");
const targetLang = document.getElementById("target-lang");
const runButton = document.getElementById("run-button");
const statusLine = document.getElementById("status");
const compiledCode = document.getElementById("compiled-code");
const executionOutput = document.getElementById("execution-output");
const diagnosticsOutput = document.getElementById("diagnostics-output");
const sequenceOutput = document.getElementById("sequence-output");
const compiledLabel = document.getElementById("compiled-label");
const exampleList = document.getElementById("example-list");
const docsList = document.getElementById("docs-list");
const docsTitle = document.getElementById("docs-title");
const docsContent = document.getElementById("docs-content");
const typeHintsOutput = document.getElementById("type-hints-output");
const aiQuestion = document.getElementById("ai-question");
const askAiButton = document.getElementById("ask-ai-button");
const aiAnswer = document.getElementById("ai-answer");
const aiMeta = document.getElementById("ai-meta");
const aiVerification = document.getElementById("ai-verification");
const playgroundPalette = document.getElementById("playground-palette");
const playgroundCanvas = document.getElementById("playground-canvas");
const playgroundSeriesOutput = document.getElementById("playground-series");
const playgroundClearButton = document.getElementById("playground-clear");
const playgroundToEditorButton = document.getElementById("playground-to-editor");
const openSequenceButton = document.getElementById("open-sequence-btn");
const openPlaygroundButton = document.getElementById("open-playground-btn");
const openGuideButton = document.getElementById("open-guide-btn");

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

async function loadDocsIndex() {
    docsList.innerHTML = "";
    try {
        const response = await fetch("/docs_index");
        if (!response.ok) {
            throw new Error(`Backend returned ${response.status}`);
        }
        const data = await response.json();
        if (!data.docs || !data.docs.length) {
            docsList.innerHTML = "<p class='sidebar-note'>No docs found.</p>";
            return;
        }

        data.docs.forEach((doc, index) => {
            const button = document.createElement("button");
            button.type = "button";
            button.className = "doc-item";
            button.textContent = doc.name;
            button.dataset.doc = doc.name;
            button.title = doc.title || doc.name;
            button.addEventListener("click", () => loadDocFile(doc.name));
            docsList.appendChild(button);

            if (index === 0) {
                loadDocFile(doc.name);
            }
        });
    } catch (error) {
        docsList.innerHTML = "<p class='sidebar-note'>Docs unavailable.</p>";
        docsTitle.textContent = "Docs unavailable";
        docsContent.textContent = `Could not load docs list.\n\n${String(error)}`;
    }
}

async function loadDocFile(name) {
    document.querySelectorAll(".doc-item").forEach((item) => {
        item.classList.toggle("active", item.dataset.doc === name);
    });

    docsTitle.textContent = `Loading ${name}...`;
    docsContent.textContent = "Loading document...";

    try {
        const response = await fetch(`/docs_file?name=${encodeURIComponent(name)}`);
        if (!response.ok) {
            throw new Error(`Backend returned ${response.status}`);
        }
        const data = await response.json();
        docsTitle.textContent = data.name || name;
        docsContent.textContent = data.content || "(empty document)";
    } catch (error) {
        docsTitle.textContent = name;
        docsContent.textContent = `Could not load document.\n\n${String(error)}`;
    }
}

function showTab(name) {
    document.querySelectorAll(".tab").forEach((tab) => {
        tab.classList.toggle("active", tab.dataset.tab === name);
    });
    document.querySelectorAll(".tab-panel").forEach((panel) => {
        panel.classList.toggle("active", panel.id === `${name}-tab`);
    });
}

function getTemplateById(id) {
    return playgroundTemplates.find((item) => item.id === id);
}

function materializeTemplate(template, values) {
    let text = typeof template === "string" ? template : template.template;
    Object.entries(values).forEach(([key, value]) => {
        text = text.replaceAll(`{{${key}}}`, value);
    });
    return text;
}

function renderPlaygroundPalette() {
    if (!playgroundPalette) return;
    playgroundPalette.innerHTML = "<h3>Blocks</h3>";
    playgroundTemplates.forEach((template) => {
        const card = document.createElement("button");
        card.type = "button";
        card.className = "playground-template";
        card.draggable = true;
        card.dataset.templateId = template.id;
        card.innerHTML = `<strong>${template.label}</strong><span>${template.lang}</span>`;
        card.addEventListener("click", () => {
            addPlaygroundBlock(template.id);
        });
        card.addEventListener("dragstart", () => {
            draggingTemplateId = template.id;
        });
        card.addEventListener("dragend", () => {
            draggingTemplateId = null;
        });
        playgroundPalette.appendChild(card);
    });
}

function addPlaygroundBlock(templateId, insertAt = null) {
    const template = getTemplateById(templateId);
    if (!template) return;
    const block = {
        uid: `${templateId}-${Date.now()}-${Math.random().toString(16).slice(2)}`,
        templateId,
        templateText: template.template,
        values: {...template.defaults}
    };
    if (insertAt === null || insertAt < 0 || insertAt > playgroundSeries.length) {
        playgroundSeries.push(block);
    } else {
        playgroundSeries.splice(insertAt, 0, block);
    }
    renderPlaygroundCanvas();
}

function updatePlaygroundSeriesPreview() {
    if (!playgroundSeriesOutput) return;
    if (!playgroundSeries.length) {
        playgroundSeriesOutput.textContent = "Drag blocks here to build a series.";
        return;
    }
    const lines = ["# Connected Series"];
    playgroundSeries.forEach((block, index) => {
        const template = getTemplateById(block.templateId);
        const rendered = materializeTemplate(block.templateText, block.values);
        lines.push(`${index + 1}. [${template.lang}] ${template.label}`);
        lines.push(rendered);
        if (index < playgroundSeries.length - 1) {
            lines.push("-> connected to next");
        }
        lines.push("");
    });
    playgroundSeriesOutput.textContent = lines.join("\n").trim();
}

function renderPlaygroundCanvas() {
    if (!playgroundCanvas) return;
    playgroundCanvas.innerHTML = "";
    playgroundSeries.forEach((block, index) => {
        const template = getTemplateById(block.templateId);
        const card = document.createElement("article");
        card.className = "playground-block";
        card.draggable = true;
        card.dataset.index = String(index);

        const header = document.createElement("header");
        header.innerHTML = `<strong>${template.label}</strong><span>${template.lang}</span>`;
        card.appendChild(header);

        const fields = document.createElement("div");
        fields.className = "playground-fields";
        Object.keys(block.values).forEach((key) => {
            const row = document.createElement("label");
            row.innerHTML = `<span>${key}</span>`;
            const input = document.createElement("input");
            input.value = block.values[key];
            input.addEventListener("input", () => {
                block.values[key] = input.value;
                codePreview.value = materializeTemplate(block.templateText, block.values);
                updatePlaygroundSeriesPreview();
            });
            row.appendChild(input);
            fields.appendChild(row);
        });
        card.appendChild(fields);

        const codePreview = document.createElement("textarea");
        codePreview.className = "playground-code";
        codePreview.value = materializeTemplate(block.templateText, block.values);
        codePreview.addEventListener("input", () => {
            block.templateText = codePreview.value;
            updatePlaygroundSeriesPreview();
        });
        card.appendChild(codePreview);

        const controls = document.createElement("div");
        controls.className = "playground-controls";
        const removeButton = document.createElement("button");
        removeButton.type = "button";
        removeButton.textContent = "Remove";
        removeButton.addEventListener("click", () => {
            playgroundSeries.splice(index, 1);
            renderPlaygroundCanvas();
        });
        controls.appendChild(removeButton);
        card.appendChild(controls);

        card.addEventListener("dragstart", () => {
            draggingSeriesIndex = index;
            card.classList.add("dragging");
        });
        card.addEventListener("dragend", () => {
            draggingSeriesIndex = null;
            card.classList.remove("dragging");
        });
        card.addEventListener("dragover", (event) => {
            event.preventDefault();
        });
        card.addEventListener("drop", (event) => {
            event.preventDefault();
            if (draggingSeriesIndex !== null && draggingSeriesIndex !== index) {
                const [moved] = playgroundSeries.splice(draggingSeriesIndex, 1);
                const targetIndex = draggingSeriesIndex < index ? index - 1 : index;
                playgroundSeries.splice(targetIndex, 0, moved);
                renderPlaygroundCanvas();
            } else if (draggingTemplateId) {
                addPlaygroundBlock(draggingTemplateId, index);
            }
        });

        playgroundCanvas.appendChild(card);

        if (index < playgroundSeries.length - 1) {
            const connector = document.createElement("div");
            connector.className = "playground-connector";
            connector.textContent = "↓ connected";
            playgroundCanvas.appendChild(connector);
        }
    });
    updatePlaygroundSeriesPreview();
}

function initializePlayground() {
    if (!playgroundCanvas) return;
    renderPlaygroundPalette();
    renderPlaygroundCanvas();

    playgroundCanvas.addEventListener("dragover", (event) => {
        event.preventDefault();
    });
    playgroundCanvas.addEventListener("drop", (event) => {
        event.preventDefault();
        if (draggingTemplateId) {
            addPlaygroundBlock(draggingTemplateId);
        }
    });

    if (playgroundClearButton) {
        playgroundClearButton.addEventListener("click", () => {
            playgroundSeries = [];
            renderPlaygroundCanvas();
        });
    }

    if (playgroundToEditorButton) {
        playgroundToEditorButton.addEventListener("click", () => {
            if (!playgroundSeries.length) {
                setStatus("Playground is empty", "error");
                return;
            }
            const code = playgroundSeries
                .map((block) => {
                    const template = getTemplateById(block.templateId);
                    const rendered = materializeTemplate(block.templateText, block.values);
                    if (template.lang === "unilingua") {
                        return rendered;
                    }
                    return `COMMENT [${template.lang}]\nCOMMENT ${rendered.replace(/\n/g, " ")}`;
                })
                .join("\n\n");
            sourceEditor.value = code;
            setStatus("Playground series sent to editor", "ready");
            showTab("compiled");
        });
    }
}

async function compileAndRun() {
    const bblText = sourceEditor.value.trim();
    const lang = targetLang.value;
    if (!bblText) {
        setStatus("Add some Unilingua source first", "error");
        return;
    }

    setStatus("Compiling...", "busy");
    runButton.disabled = true;
    compiledLabel.textContent = languageLabels[lang];
    compiledCode.textContent = "";
    executionOutput.textContent = "";
    diagnosticsOutput.textContent = "Checking...";
    typeHintsOutput.textContent = "Deriving hints from diagnostics and docs...";
    sequenceOutput.textContent = "Building sequence...";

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
        typeHintsOutput.textContent = data.typeHints && data.typeHints.length
            ? data.typeHints.join("\n")
            : "No type hints available for this run.";
        sequenceOutput.textContent = data.sequenceText || "Sequence details unavailable.";
        const ok = data.status === "ok";
        setStatus(ok ? "Run complete" : "Run failed (see diagnostics/output)", ok ? "ready" : "error");
        showTab("sequence");
    } catch (error) {
        setStatus("Backend unavailable", "error");
        executionOutput.textContent = [
            "Could not reach the Unilingua IDE backend.",
            "Start it with: python start_ide.py",
            "",
            String(error)
        ].join("\n");
        typeHintsOutput.textContent = "Type hints unavailable because backend request failed.";
        sequenceOutput.textContent = "Sequence unavailable because backend request failed.";
        showTab("output");
    } finally {
        runButton.disabled = false;
    }
}

async function askAiTutor() {
    const question = aiQuestion.value.trim();
    if (!question) {
        aiAnswer.textContent = "Ask a question first (for example: Why is CALL failing in my program?).";
        aiQuestion.focus();
        return;
    }

    askAiButton.disabled = true;
    aiMeta.textContent = "Querying tutor...";
    aiVerification.textContent = "Verification: validating draft answer against docs...";
    aiAnswer.textContent = "Thinking with docs retrieval...";

    try {
        const response = await fetch("/ask_unilingua", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({
                question,
                code: sourceEditor.value
            })
        });
        if (!response.ok) {
            throw new Error(`Backend returned ${response.status}`);
        }
        const data = await response.json();
        const sources = data.sources && data.sources.length
            ? `\n\nSources:\n- ${data.sources.join("\n- ")}`
            : "";
        const warning = data.warning ? `\n\nWarning: ${data.warning}` : "";
        aiAnswer.textContent = `${data.answer || "No answer returned."}${sources}${warning}`;
        aiMeta.textContent = `Mode: ${data.retrievalMode || "unknown"} | Model: ${data.model || "n/a"}`;
        aiVerification.textContent = `Verification: ${data.verification || "No verification note returned (fallback or legacy response)."}`;
        showTab("ai");
    } catch (error) {
        aiMeta.textContent = "Tutor unavailable";
        aiVerification.textContent = "Verification: unavailable because tutor request failed.";
        aiAnswer.textContent = [
            "Could not reach AI tutor endpoint.",
            "Ensure backend is running and Ollama is available (optional but recommended).",
            "",
            String(error)
        ].join("\n");
    } finally {
        askAiButton.disabled = false;
    }
}

function displayTiming(timing) {
    const timingElement = document.getElementById("timing-output");
    if (timingElement) {
        timingElement.textContent = `Execution Time: ${timing.toFixed(3)} seconds`;
    }
}

function handleRunResponse(response) {
    if (response.timing !== undefined) {
        displayTiming(response.timing);
    }
}

document.querySelectorAll(".tab").forEach((tab) => {
    tab.addEventListener("click", () => showTab(tab.dataset.tab));
});

targetLang.addEventListener("change", () => {
    compiledLabel.textContent = languageLabels[targetLang.value];
});

runButton.addEventListener("click", compileAndRun);
askAiButton.addEventListener("click", askAiTutor);

if (openSequenceButton) {
    openSequenceButton.addEventListener("click", () => {
        showTab("sequence");
    });
}

if (openPlaygroundButton) {
    openPlaygroundButton.addEventListener("click", () => {
        showTab("playground");
    });
}

if (openGuideButton) {
    openGuideButton.addEventListener("click", () => {
        loadDocFile("UNILINGUA_USER_GUIDE.md");
        showTab("docs");
    });
}

sourceEditor.addEventListener("keydown", (event) => {
    const isRunShortcut = (event.ctrlKey || event.metaKey) && event.key === "Enter";
    if (!isRunShortcut) {
        return;
    }
    event.preventDefault();
    compileAndRun();
});

renderExamples();
loadDocsIndex();
loadExample("classes");
initializePlayground();
