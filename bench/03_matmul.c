// Dense 70x70 integer matrix product on flat arrays, repeated.
int a[4900];
int b[4900];
int c[4900];

int main() {
    int n = 70;
    for (int i = 0; i < n; i++) {
        for (int j = 0; j < n; j++) {
            a[i * n + j] = (i + j) % 10;
            b[i * n + j] = (i * j) % 10;
        }
    }
    int check = 0;
    for (int rep = 0; rep < 60; rep++) {
        for (int i = 0; i < n; i++) {
            for (int j = 0; j < n; j++) {
                int s = 0;
                for (int k = 0; k < n; k++) {
                    s += a[i * n + k] * b[k * n + j];
                }
                c[i * n + j] = s;
            }
        }
        check = (check + c[n * n - 1] + c[0]) % 1000003;
    }
    return check % 251;
}
