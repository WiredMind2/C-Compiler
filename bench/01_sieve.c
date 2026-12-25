// Sieve of Eratosthenes on a global array, repeated.
int sieve[1000000];

int main() {
    int count = 0;
    for (int rep = 0; rep < 20; rep++) {
        for (int i = 0; i < 1000000; i++) {
            sieve[i] = 1;
        }
        for (int i = 2; i * i < 1000000; i++) {
            if (sieve[i]) {
                for (int j = i * i; j < 1000000; j += i) {
                    sieve[j] = 0;
                }
            }
        }
        count = 0;
        for (int i = 2; i < 1000000; i++) {
            count += sieve[i];
        }
    }
    return count % 251;
}
