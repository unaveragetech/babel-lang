/**
 * Visual Runtime Compiler for Unilingua
 * Shows side-by-side execution of Unilingua source and target (e.g. Python) code,
 * with a pointer for each, and output for each step.
 *
 * Usage:
 *   visualRuntime(unilinguaLines, targetLines, { runStepCallback, outputCallback });
 */

class VisualRuntime {
    constructor(unilinguaLines, targetLines, options = {}) {
        this.unilinguaLines = unilinguaLines;
        this.targetLines = targetLines;
        this.unilinguaPointer = 0;
        this.targetPointer = 0;
        this.unilinguaOutput = [];
        this.targetOutput = [];
        this.runStepCallback = options.runStepCallback || (() => {});
        this.outputCallback = options.outputCallback || (() => {});
        this.running = false;
    }

    reset() {
        this.unilinguaPointer = 0;
        this.targetPointer = 0;
        this.unilinguaOutput = [];
        this.targetOutput = [];
        this.running = false;
        this.runStepCallback(this.getState());
    }

    getState() {
        return {
            unilinguaPointer: this.unilinguaPointer,
            targetPointer: this.targetPointer,
            unilinguaOutput: [...this.unilinguaOutput],
            targetOutput: [...this.targetOutput],
            unilinguaLines: this.unilinguaLines,
            targetLines: this.targetLines
        };
    }

    async runStep() {
        if (this.unilinguaPointer < this.unilinguaLines.length) {
            // Simulate Unilingua execution (just echo the line for now)
            let line = this.unilinguaLines[this.unilinguaPointer];
            if (line.trim().startsWith("PRINT")) {
                let msg = line.replace(/^PRINT\s*/, "");
                this.unilinguaOutput.push(msg);
            }
            this.unilinguaPointer++;
        }
        if (this.targetPointer < this.targetLines.length) {
            // Simulate Python execution (just echo the line for now)
            let line = this.targetLines[this.targetPointer];
            if (line.trim().startsWith("print(")) {
                let msg = line.replace(/^print\((.*)\)$/, "$1");
                this.targetOutput.push(String(parsePreviewValue(msg)));
            }
            this.targetPointer++;
        }
        this.runStepCallback(this.getState());
    }

    async runAll(delay = 500) {
        this.running = true;
        while (
            (this.unilinguaPointer < this.unilinguaLines.length ||
                this.targetPointer < this.targetLines.length) &&
            this.running
        ) {
            await this.runStep();
            await new Promise((resolve) => setTimeout(resolve, delay));
        }
        this.running = false;
    }

    stop() {
        this.running = false;
    }
}

function parsePreviewValue(expr) {
    const value = expr.trim();
    if ((value.startsWith('"') && value.endsWith('"')) || (value.startsWith("'") && value.endsWith("'"))) {
        return value.slice(1, -1);
    }
    if (/^-?\d+(\.\d+)?$/.test(value)) {
        return Number(value);
    }
    if (/^(true|false)$/i.test(value)) {
        return value.toLowerCase() === "true";
    }
    return value;
}

// UI integration for IDE (assumes you have #unilingua-code, #target-code, #unilingua-output, #target-output, #step-btn, #run-btn)
function setupVisualRuntimeUI(unilinguaLines, targetLines) {
    const vr = new VisualRuntime(unilinguaLines, targetLines, {
        runStepCallback: updateUI
    });

    function updateUI(state) {
        // Highlight pointers
        let unilinguaHtml = state.unilinguaLines
            .map((l, i) =>
                i === state.unilinguaPointer
                    ? `<span class="pointer">> </span><span class="current">${l}</span>`
                    : `<span class="spacer">&nbsp;&nbsp;</span>${l}`
            )
            .join("<br>");
        let targetHtml = state.targetLines
            .map((l, i) =>
                i === state.targetPointer
                    ? `<span class="pointer">> </span><span class="current">${l}</span>`
                    : `<span class="spacer">&nbsp;&nbsp;</span>${l}`
            )
            .join("<br>");
        document.getElementById("unilingua-code").innerHTML = unilinguaHtml;
        document.getElementById("target-code").innerHTML = targetHtml;
        document.getElementById("unilingua-output").innerText = state.unilinguaOutput.join("\n");
        document.getElementById("target-output").innerText = state.targetOutput.join("\n");
    }

    document.getElementById("step-btn").onclick = () => vr.runStep();
    document.getElementById("run-btn").onclick = () => vr.runAll(500);
    document.getElementById("reset-btn").onclick = () => vr.reset();

    vr.reset();
}

// Export for use in IDE
window.VisualRuntime = VisualRuntime;
window.setupVisualRuntimeUI = setupVisualRuntimeUI;
