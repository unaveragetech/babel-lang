import java.util.Arrays;

public class Output {
    public static String _unilingua_text(int[] values) {
        return Arrays.toString(values);
    }

    public static String _unilingua_text(Object value) {
        if (value instanceof int[]) { return Arrays.toString((int[]) value); }
        return String.valueOf(value);
    }

    public static String _unilingua_join(Object... parts) {
        StringBuilder builder = new StringBuilder();
        for (Object part : parts) { builder.append(_unilingua_text(part)); }
        return builder.toString();
    }

    public static int[] _unilingua_append(int[] values, int item) {
        int[] copy = Arrays.copyOf(values, values.length + 1);
        copy[copy.length - 1] = item;
        return copy;
    }

    public static int[] _unilingua_range(int start, int end, int step) {
        if (step == 0) { throw new IllegalArgumentException("RANGE step cannot be 0"); }
        int size = Math.max(0, ((end - start) / step) + 1);
        int[] values = new int[size];
        int value = start;
        for (int i = 0; i < size; i++) {
            values[i] = value;
            value += step;
        }
        return values;
    }

    public static void print_header() {
        System.out.println(_unilingua_join("============================================"));
        System.out.println(_unilingua_join("      UNILINGUA CROSS-LANG TERMINAL SHOWCASE    "));
        System.out.println(_unilingua_join("============================================"));
    }

    public static int fib(int n) {
        if (n <= 1) {
            return n;
        }
        else {
            return fib(n - 1)+ fib(n - 2);
        }
    }

    public static boolean is_prime(int n) {
        if (n <= 1) {
            return false;
        }
        if (n == 2) {
            return true;
        }
        if (n % 2 == 0) {
            return false;
        }
        int d = 3;
        while (d * d <= n) {
            if (n % d == 0) {
                return false;
            }
            d += 2;
        }
        return true;
    }

    public static int sum_values(int values) {
        int total = 0;
        for (int v : values) {
            total += v;
        }
        return total;
    }

    public static void show_menu(int page) {
        System.out.println(_unilingua_join(""));
        System.out.println(_unilingua_join("[MAIN MENU]"));
        if (page == 1) {
            System.out.println(_unilingua_join("1) Algorithms Panel"));
            System.out.println(_unilingua_join("2) Scores Panel"));
            System.out.println(_unilingua_join("3) Prime Scanner Panel"));
        }
        else if (page == 2) {
            System.out.println(_unilingua_join("1) Detail: recursion and loops"));
            System.out.println(_unilingua_join("2) Detail: arrays and aggregation"));
            System.out.println(_unilingua_join("3) Detail: control flow and guards"));
        }
        else {
            System.out.println(_unilingua_join("1) Exit summary"));
            System.out.println(_unilingua_join("2) Output complete"));
            System.out.println(_unilingua_join("3) Thank you for testing Unilingua"));
        }
    }

    public static void run_algorithms_panel() {
        System.out.println(_unilingua_join(""));
        System.out.println(_unilingua_join("[Algorithms Panel]"));
        int n = 10;
        int f = fib(n);
        System.out.println(_unilingua_join("fib(", n, ") = ", f));
        int x = 84;
        int y = 15;
        int sum = x + y;
        int diff = x - y;
        int product = x * y;
        int rem = x % y;
        System.out.println(_unilingua_join("x=", x, ", y=", y));
        System.out.println(_unilingua_join("sum=", sum, ", diff=", diff));
        System.out.println(_unilingua_join("product=", product, ", remainder=", rem));
    }

    public static void run_scores_panel() {
        System.out.println(_unilingua_join(""));
        System.out.println(_unilingua_join("[Scores Panel]"));
        int[] scores = new int[]{78, 85, 91};
        scores = _unilingua_append(scores, 88);
        scores[0] = 80;
        int count = scores.length;
        int total = sum_values(scores);
        int avg = total / count;
        System.out.println(_unilingua_join("scores=", scores));
        System.out.println(_unilingua_join("count=", count, ", total=", total, ", avg=", avg));
        boolean honors = false;
        if (avg >= 90 || (avg >= 85 && count > 3)) {
            honors = true;
        }
        if (honors) {
            System.out.println(_unilingua_join("classification=HONORS"));
        }
        else {
            System.out.println(_unilingua_join("classification=STANDARD"));
        }
        System.out.println(_unilingua_join("high band entries:"));
        for (int s : scores) {
            if (s < 85) {
                continue;
            }
            System.out.println(_unilingua_join(" - ", s));
        }
    }

    public static void run_prime_panel(int limit) {
        System.out.println(_unilingua_join(""));
        System.out.println(_unilingua_join("[Prime Scanner Panel]"));
        System.out.println(_unilingua_join("scan limit=", limit));
        for (int p : _unilingua_range(2, limit, 1)) {
            if (p == 9) {
                continue;
            }
            if (p > 19) {
                break;
            }
            if (is_prime(p)) {
                System.out.println(_unilingua_join("prime=", p));
            }
        }
    }

    public static void run_footer() {
        System.out.println(_unilingua_join(""));
        System.out.println(_unilingua_join("[Summary]"));
        System.out.println(_unilingua_join("Features covered:"));
        System.out.println(_unilingua_join("- DOC and COMMENT"));
        System.out.println(_unilingua_join("- DEFINE/RETURN/CALL (with and without args)"));
        System.out.println(_unilingua_join("- IF/ELSE IF/ELSE"));
        System.out.println(_unilingua_join("- WHILE and FOR IN RANGE"));
        System.out.println(_unilingua_join("- BREAK and CONTINUE"));
        System.out.println(_unilingua_join("- Arrays: literal, APPEND, index set/read, LENGTH OF"));
        System.out.println(_unilingua_join("- Types: int, bool, array[int], void"));
    }

    public static void main(String[] args) {
        /* Cross-language Unilingua TUI showcase */
        // This script is designed to be cross-target friendly and showcase core Unilingua features.
        print_header();
        int page = 1;
        while (page <= 3) {
            show_menu(page);
            if (page == 1) {
                run_algorithms_panel();
            }
            else if (page == 2) {
                run_scores_panel();
            }
            else {
                run_prime_panel(25);
            }
            page += 1;
        }
        run_footer();
    }
}
