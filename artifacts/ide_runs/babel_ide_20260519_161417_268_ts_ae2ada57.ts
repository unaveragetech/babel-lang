'use strict';

class Counter {
    value: number;
    constructor(seed: number) {
        this.value = seed;
    }
    inc(delta: number): number {
        this.value = this.value + delta;
        return this.value;
    }
}

let c: Counter = new Counter(10);
console.log("Counter=" + c.inc(5));
