// An uninitialized global array must reserve all of its elements, not just the first.
int big[1000000];
char small[16];

int main() {
    for (int i = 0; i < 1000000; i++) {
        big[i] = i % 7;
    }
    for (int i = 0; i < 16; i++) {
        small[i] = i;
    }
    int sum = 0;
    for (int i = 999990; i < 1000000; i++) {
        sum += big[i];
    }
    return sum + small[15];
}
