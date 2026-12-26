// Bubble sort of 6000 pseudo-random values.
int main() {
    int arr[6000];
    int n = 6000;
    int x = 12345;
    for (int i = 0; i < n; i++) {
        x = (x * 75 + 74) % 65537;
        arr[i] = x;
    }
    for (int i = 0; i < n - 1; i++) {
        for (int j = 0; j < n - 1 - i; j++) {
            if (arr[j] > arr[j + 1]) {
                int tmp = arr[j];
                arr[j] = arr[j + 1];
                arr[j + 1] = tmp;
            }
        }
    }
    int check = 0;
    for (int i = 0; i < n; i++) {
        check = (check * 31 + arr[i]) % 1000003;
    }
    return check % 251;
}
