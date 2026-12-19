'use strict';

class Counter {
    constructor(seed) {
        this.value = seed;
    }
    inc(delta) {
        this.value = this.value + delta;
        return this.value;
    }
}

var c = new Counter(10);
console.log("Counter=" + c.inc(5));
