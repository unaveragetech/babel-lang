import java.util.Arrays;

public class Output {
    public static String _babel_text(int[] values) {
        return Arrays.toString(values);
    }

    public static String _babel_text(Object value) {
        if (value instanceof int[]) { return Arrays.toString((int[]) value); }
        return String.valueOf(value);
    }

    public static String _babel_join(Object... parts) {
        StringBuilder builder = new StringBuilder();
        for (Object part : parts) { builder.append(_babel_text(part)); }
        return builder.toString();
    }

    public static int[] _babel_append(int[] values, int item) {
        int[] copy = Arrays.copyOf(values, values.length + 1);
        copy[copy.length - 1] = item;
        return copy;
    }

    public static int[] _babel_range(int start, int end, int step) {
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

    public static int[] MEM_NEW(int size) { return new int[size]; }
    public static int MEM_GET(int[] buf, int idx) { return buf[idx]; }
    public static int MEM_SET(int[] buf, int idx, int value) { buf[idx] = value; return value; }
    public static int MEM_LEN(int[] buf) { return buf.length; }

    public static class Counter {
        public int value;
        public Counter(int seed) {
            this.value = seed;
        }
        public int inc(int delta) {
            this.value = this.value + delta;
            return this.value;
        }
    }

    public static void main(String[] args) {
        Counter c = new Counter(10);
        System.out.println(_babel_join("Counter=", c.inc(5)));
    }
}
