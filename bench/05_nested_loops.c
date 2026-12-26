// Tight nested loops with arithmetic and a modulo.
int main() {
    int s = 0;
    for (int i = 0; i < 8000; i++) {
        for (int j = 0; j < 8000; j++) {
            s = (s + i * j + (i ^ j)) % 1000003;
        }
    }
    return s % 251;
}
