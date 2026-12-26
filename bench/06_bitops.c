// Population count by shifting, over a range of integers.
int popcount(int x) {
    int c = 0;
    while (x != 0) {
        c += x & 1;
        x = x >> 1;
    }
    return c;
}

int main() {
    int total = 0;
    for (int i = 0; i < 12000000; i++) {
        total += popcount(i);
    }
    return total % 251;
}
