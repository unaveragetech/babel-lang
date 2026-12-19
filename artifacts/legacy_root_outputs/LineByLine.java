public class Output {
    public static int max(int a, int b) {
        System.out.println("Entering max with a=" + a + ", b=" + b);
        if (a > b) {
            System.out.println("Returning a from max: " + a);
            return a;
        }
        System.out.println("Returning b from max: " + b);
        return b;
    }
    public static int fibonacci(int n) {
        System.out.println("Entering fibonacci with n=" + n);
        // Base cases for recursion
        if (n <= 1) {
            System.out.println("Returning n from fibonacci (base case): " + n);
            return n;
        }
        // Calculate fibonacci recursively
        int a = fibonacci(n - 1);
        System.out.println("Computed a=fibonacci(n-1): " + a);
        int b = fibonacci(n - 2);
        System.out.println("Computed b=fibonacci(n-2): " + b);
        System.out.println("Returning sum of a and b from fibonacci: " + (a + b));
        return a + b;
    }
    public static void main(String[] args) {
        /* A complex test program demonstrating Babel's features */
        // Test the functions
        int value1 = 5;
        System.out.println("Set value1 to: " + value1);
        int value2 = 3;
        System.out.println("Set value2 to: " + value2);
        int larger = max(value1, value2);
        System.out.println("Larger value is: " + larger);
        int fib_num = 6;
        System.out.println("Set fib_num to: " + fib_num);
        int result = fibonacci(fib_num);
        System.out.println("Fibonacci of " + fib_num + " is: " + result);
        // Demonstrate nested loops
        int i = 0;
        while (i < 3) {
            System.out.println("Outer loop: " + i);
            int j = 0;
            while (j < 2) {
                System.out.println("  Inner loop: " + j);
                j += 1;
            }
            i += 1;
        }
    }
}