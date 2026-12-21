# Unilingua next to other languages

How does Unilingua actually compare? This page puts the same small programs side by side, shows the numbers, and is honest about where Unilingua is shorter, where it isn't, and what it's really trading for.

Every non-Unilingua snippet below was written the way you'd normally write it and **run to make sure it prints exactly the same output** as the Unilingua version.

---

## Program 1: grade a few scores

Output, in every language:

```
95 -> A
82 -> B
40 -> Keep going
```

<table>
<tr><th>Unilingua</th><th>Python</th></tr>
<tr><td>

```unilingua
function grade(score)
    if score >= 90
        return "A"
    else if score >= 80
        return "B"
    else
        return "Keep going"

for each s in [95, 82, 40]
    print s + " -> " + grade(s)
```

</td><td>

```python
def grade(score):
    if score >= 90:
        return "A"
    elif score >= 80:
        return "B"
    else:
        return "Keep going"

for s in [95, 82, 40]:
    print(f"{s} -> {grade(s)}")
```

</td></tr>
<tr><th>JavaScript</th><th>Rust</th></tr>
<tr><td>

```js
function grade(score) {
  if (score >= 90) return "A";
  else if (score >= 80) return "B";
  else return "Keep going";
}

for (const s of [95, 82, 40]) {
  console.log(`${s} -> ${grade(s)}`);
}
```

</td><td>

```rust
fn grade(score: i32) -> &'static str {
    if score >= 90 { "A" }
    else if score >= 80 { "B" }
    else { "Keep going" }
}

fn main() {
    for s in [95, 82, 40] {
        println!("{} -> {}", s, grade(s));
    }
}
```

</td></tr>
<tr><th>Java</th><th>C</th></tr>
<tr><td>

```java
public class Main {
    static String grade(int score) {
        if (score >= 90) return "A";
        else if (score >= 80) return "B";
        else return "Keep going";
    }

    public static void main(String[] args) {
        int[] scores = {95, 82, 40};
        for (int s : scores) {
            System.out.println(s + " -> " + grade(s));
        }
    }
}
```

</td><td>

```c
#include <stdio.h>

const char *grade(int score) {
    if (score >= 90) return "A";
    else if (score >= 80) return "B";
    else return "Keep going";
}

int main(void) {
    int scores[] = {95, 82, 40};
    for (int i = 0; i < 3; i++) {
        printf("%d -> %s\n", scores[i], grade(scores[i]));
    }
    return 0;
}
```

</td></tr>
</table>

![Source size for the grade program](img/size_grade.svg)

## Program 2: sum and average a list

Output, in every language:

```
Total: 17
Average: 4.25
```

<table>
<tr><th>Unilingua</th><th>Python</th></tr>
<tr><td>

```unilingua
nums = [3, 4, 8, 2]
total = 0
for each n in nums
    total += n
print "Total: " + total
print "Average: " + total / LENGTH OF nums
```

</td><td>

```python
nums = [3, 4, 8, 2]
total = 0
for n in nums:
    total += n
print("Total: " + str(total))
print("Average: " + str(total / len(nums)))
```

</td></tr>
<tr><th>JavaScript</th><th>Rust</th></tr>
<tr><td>

```js
const nums = [3, 4, 8, 2];
let total = 0;
for (const n of nums) {
  total += n;
}
console.log("Total: " + total);
console.log("Average: " + total / nums.length);
```

</td><td>

```rust
fn main() {
    let nums = [3, 4, 8, 2];
    let mut total = 0;
    for n in nums {
        total += n;
    }
    println!("Total: {}", total);
    println!("Average: {}", total as f64 / nums.len() as f64);
}
```

</td></tr>
<tr><th>Java</th><th>C</th></tr>
<tr><td>

```java
public class S {
    public static void main(String[] args) {
        int[] nums = {3, 4, 8, 2};
        int total = 0;
        for (int n : nums) {
            total += n;
        }
        System.out.println("Total: " + total);
        System.out.println("Average: " + (double) total / nums.length);
    }
}
```

</td><td>

```c
#include <stdio.h>

int main(void) {
    int nums[] = {3, 4, 8, 2};
    int len = sizeof(nums) / sizeof(nums[0]);
    int total = 0;
    for (int i = 0; i < len; i++) {
        total += nums[i];
    }
    printf("Total: %d\n", total);
    printf("Average: %g\n", (double) total / len);
    return 0;
}
```

</td></tr>
</table>

![Source size for the sum program](img/size_sum.svg)

### Reading the charts honestly

Unilingua is **about the same size as Python and JavaScript** (a few characters either way), a little under Rust, and roughly 40 to 60 percent of Java and C. If shortness were the whole story, Python would already have won.

The real difference is in how many things you have to *know and remember* to write those lines. Look at what the Java and C versions needed that had nothing to do with the idea: a class wrapper, `main`, `#include`, array lengths worked out by hand, format codes like `%d` and `%g`, casts like `(double)` so that the average isn't rounded down. Unilingua (like Python) lets you say the idea and moves on.

## Little things, side by side

| You want to... | Unilingua | Python | JavaScript | Java | Rust | C |
|---|---|---|---|---|---|---|
| make a variable | `x = 5` | `x = 5` | `let x = 5;` | `int x = 5;` | `let mut x = 5;` | `int x = 5;` |
| count 1 to 5 | `for i in 1 to 5` | `for i in range(1, 6):` | `for (let i = 1; i <= 5; i++) {` | `for (int i = 1; i <= 5; i++) {` | `for i in 1..=5 {` | `for (int i = 1; i <= 5; i++) {` |
| repeat 3 times | `repeat 3 times` | `for _ in range(3):` | `for (let i = 0; i < 3; i++) {` | `for (int i = 0; i < 3; i++) {` | `for _ in 0..3 {` | `for (int i = 0; i < 3; i++) {` |
| loop over a list | `for each n in nums` | `for n in nums:` | `for (const n of nums) {` | `for (int n : nums) {` | `for n in nums {` | index loop by hand |
| add to a list | `append 4 to nums` | `nums.append(4)` | `nums.push(4);` | `nums.add(4);` | `nums.push(4);` | grow memory by hand |
| list length | `LENGTH OF nums` | `len(nums)` | `nums.length` | `nums.size()` | `nums.len()` | no built-in |
| print | `print x` | `print(x)` | `console.log(x);` | `System.out.println(x);` | `println!("{}", x);` | `printf("%d\n", x);` |
| make an object | `NEW Account WITH "Mina" AND 100` | `Account("Mina", 100)` | `new Account("Mina", 100)` | `new Account("Mina", 100)` | `Account::new("Mina", 100)` | `Account_new("Mina", 100)` (by convention) |

## What each language makes you carry

A tick means you have to deal with it in an ordinary program.

| | Unilingua | Python | JavaScript | Java | Rust | C |
|---|:-:|:-:|:-:|:-:|:-:|:-:|
| semicolons at line ends | | | ✔ (by habit) | ✔ | ✔ | ✔ |
| braces around blocks | | | ✔ | ✔ | ✔ | ✔ |
| a `main` wrapper | | | | ✔ (inside a class) | ✔ | ✔ |
| an import or include to print | | | | | | ✔ |
| declare the type of every variable | | | | ✔ | sometimes | ✔ |
| work out your own list length | | | | | | ✔ |
| think about who owns / frees memory | | | | | ✔ | ✔ |

## The quiet differences

The same-looking line can mean different things in different languages. These are the surprises Unilingua was designed to smooth out, and why every translated program is tested against the same answers.

| Question | Unilingua | Python | JavaScript | Java | Rust | C |
|---|---|---|---|---|---|---|
| `10 / 4` | **2.5** | 2.5 | 2.5 | 2 | 2 | 2 |
| `-7 % 3` | **2** | 2 | -1 | -1 | -1 | -1 |
| `"Total: " + 5` | **Total: 5** | error | Total: 5 | Total: 5 | doesn't compile | doesn't compile |
| prints `true` as | **true** | True | true | true | true | no boolean printing |
| pass a list to a function | **shared** | shared | shared | shared | you choose (move, borrow, copy) | you pass a pointer |

(Java, Rust and C show `2` for `10 / 4` because both numbers are whole, so the result is whole too.)

Unilingua doesn't invent new answers here. It picks the one a person would expect, mostly the Python-friendly one, and then makes sure every language it can become gives the same one.

## Where Unilingua sits

```mermaid
flowchart LR
    A["Unilingua<br/>(you write the idea)"] --> B["One meaning<br/>(the interpreter)"]
    B --> C[Python]
    B --> D[JavaScript / TypeScript]
    B --> E[Java]
    B --> F[Rust]
    B --> G["C / C++"]
```

- **Versus Python:** about the same feel and length. Unilingua adds a spelled-out style (`SET x TO 5`, `CALL f WITH a AND b`), stricter and more predictable number and text rules, and the ability to become other languages.
- **Versus JavaScript:** no `;`, no `{}`, no `===` vs `==`, and `+` doesn't surprise you.
- **Versus Java / C / Rust:** the biggest saving. You describe the idea; Unilingua works out the types, the wrappers and the memory handling when it translates.
- **Versus all of them:** one program, seven possible outputs, all tested to agree.

## When you should reach for something else

Unilingua is meant for clear, small programs and for learning. For large systems, heavy libraries, graphics, or squeezing out every last bit of speed, use the real language directly. The nice part: Unilingua can write the first draft in that language for you.
