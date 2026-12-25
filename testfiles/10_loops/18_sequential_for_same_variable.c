// Two sibling for loops declaring the same loop variable must each get their own `i`.
int main() {
    int check = 0;
    for (int i = 0; i < 4; i++) {
        check = check + 1;
    }
    for (int i = 0; i < 4; i++) {
        check = check * 10 + i;
    }
    int arr[4];
    for (int i = 0; i < 4; i++) {
        arr[i] = i + 1;
    }
    int sum = 0;
    for (int i = 0; i < 4; i++) {
        sum = sum * 10 + arr[i];
    }
    return (check + sum) % 251;
}
