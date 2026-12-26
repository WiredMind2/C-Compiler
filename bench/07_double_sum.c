// Floating point accumulation loop.
int main() {
    double x = 0.0;
    for (int i = 1; i < 20000000; i++) {
        x = x + 1.5 * i - 0.25 * (i % 7);
    }
    int r = x / 1000000.0;
    return r % 251;
}
