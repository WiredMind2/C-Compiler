// A parameter or a for-init variable hides a global of the same name only inside its own scope,
// and never writes to it.
int i = 42;
int a[4];

int parameter(int i) {
    i = i + 1;
    return i;
}

int main() {
    int sum = 0;
    for (int i = 0; i < 3; i++) {
        sum = sum + i;
    }
    for (int a = 0; a < 3; a++) {
        sum = sum + a;
    }
    a[2] = 5;
    return parameter(7) + i + a[2] + sum;
}
