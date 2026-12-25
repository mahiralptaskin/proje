#include "input.hpp"
#include "algorithm.hpp"
#include "preprocess.hpp"
#include <bits/stdc++.h>
using ll = long long;
using namespace std;

int main() {
    auto input = Input();
    auto pp = Preprocess(input);
    for (double i : pp.score) {
        std::cout << i << " ";
    }
    std::cout << "\n";
}