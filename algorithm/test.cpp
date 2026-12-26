#include "input.hpp"
#include "algorithm.hpp"
#include "preprocess.hpp"
#include <bits/stdc++.h>
using ll = long long;
using namespace std;

int main() {
    auto input = Input();
    auto pp = Preprocess(input);
    // for (double i : pp.score) {
    //     std::cout << i << " ";
    // }
    // std::cout << "\n";

    // for test "Configuration"
    // vector<int> chosen;
    // for (int i = 0; i < input.stationc; i++) {
    //     int elem;
    //     assert(cin >> elem);
    //     chosen.push_back(elem);
    // }

    // double score = calculate_score(input, pp, chosen);
    // assert(abs(score - calculate_score_fast(input, pp, chosen)) < 1e-9);
    // cout << score << "\n";

    auto result = SolutionGeneral(input);
    cout << result.best.score << "\n";
    for (int i : result.best.chosen) cout << i << " ";
    cout << "\n";
}
