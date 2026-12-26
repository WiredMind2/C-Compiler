// Longest Collatz chain below 100000 (peak value stays inside int), repeated.
int main() {
    int best = 0;
    int bestn = 0;
    for (int rep = 0; rep < 4; rep++) {
        best = 0;
        bestn = 0;
        for (int n = 1; n < 100000; n++) {
            int x = n;
            int len = 1;
            while (x != 1) {
                if (x % 2 == 0) {
                    x = x / 2;
                } else {
                    x = 3 * x + 1;
                }
                len++;
            }
            if (len > best) {
                best = len;
                bestn = n;
            }
        }
    }
    return (best + bestn) % 251;
}
