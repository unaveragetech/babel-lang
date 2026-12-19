/**
 * Visual Runtime Compiler for Babel
 * Shows side-by-side execution of Babel source and target (e.g. Python) code,
 * with a pointer for each, and output for each step.
 *
 * Usage:
 *   visualRuntime(babelLines, targetLines, { runStepCallback, outputCallback });
 */

class VisualRuntime {
    constructor(babelLines, targetLines, options = {}) {
        this.babelLines = babelLines;
        this.targetLines = targetLines;
        this.babelPointer = 0;
        this.targetPointer = 0;
        this.babelOutput = [];
        this.targetOutput = [];
        this.runStepCallback = options.runStepCallback || (() => {});
        this.outputCallback = options.outputCallback || (() => {});
        this.running = false;
    }

    reset() {
        this.babelPointer = 0;
        this.targetPointer = 0;
        this.babelOutput = [];
        this.targetOutput = [];
        this.running = false;
        this.runStepCallback(this.getState());
    }

    getState() {
        return {
            babelPointer: this.babelPointer,
            targetPointer: this.targetPointer,
            babelOutput: [...this.babelOutput],
            targetOutput: [...this.targetOutput],
            babelLines: this.babelLines,
            targetLines: this.targetLines
        };
    }

    async runStep() {
        if (this.babelPointer < this.babelLines.length) {
            // Simulate Babel execution (just echo the line for now)
            let line = this.babelLines[this.babelPointer];
            if (line.trim().startsWith("PRINT")) {
                let msg = line.replace(/^PRINT\s*/, "");
                this.babelOutput.push(msg);
            }
            this.babelPointer++;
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
            (this.babelPointer < this.babelLines.length ||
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

// UI integration for IDE (assumes you have #babel-code, #target-code, #babel-output, #target-output, #step-btn, #run-btn)
function setupVisualRuntimeUI(babelLines, targetLines) {
    const vr = new VisualRuntime(babelLines, targetLines, {
        runStepCallback: updateUI
    });

    function updateUI(state) {
        // Highlight pointers
        let babelHtml = state.babelLines
            .map((l, i) =>
                i === state.babelPointer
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
        document.getElementById("babel-code").innerHTML = babelHtml;
        document.getElementById("target-code").innerHTML = targetHtml;
        document.getElementById("babel-output").innerText = state.babelOutput.join("\n");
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
