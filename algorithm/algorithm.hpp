#pragma once

#include "input.hpp"
#include "preprocess.hpp"
#include <algorithm>
#include <cassert>
#include <cmath>
#include <limits>
#include <utility>
#include <vector>
#include <random>

std::mt19937 rng(std::random_device{}());

/// @brief Her bir aday dugumu hesaba katarak konfigurasyonun puanini hesaplar. Yaptigi asil onemli islem, her bir dugum icin
/// @brief bir kez sayilan bir ozellik olan kapasiteyi hesaplamak. Istasyonlardan multisource dijkstra baslatir.
/// @brief Yavastir, `calculate_score_fast`'in dogrulugunu test etmek icin tutulur.
/// @brief O(n log n) calisir.
/// @param input Input tipinde oge. Girdinin kendisi.
/// @param preprocess Her bir aday dugumun basit skorunun islenmis hali.
/// @param stations Secilen dugumler, yani istasyonlar.
/// @return 0-100 arasi skor.
inline double calculate_score(Input& input, Preprocess& preprocess, std::vector<int>& stations) {
    assert(input.stationc <= input.candidatec);
    assert(std::size(stations) == input.stationc);

    double covered = 0;

    PQ<std::pair<double, int>> pq;
    for (int station : stations) {
        pq.push({0, station});
    }
    std::vector<bool> visited(input.nodec);
    while (pq.size()) {
        auto [cur_dist, cur_node] = pq.top();
        pq.pop();
        if (visited[cur_node]) continue;
        visited[cur_node] = true;

        covered += input.capacity.weight[cur_node] * std::exp2(-cur_dist / input.capacity.half_dist);
        for (auto [tar_node, tar_dist] : input.inv[cur_node]) {
            if (!visited[tar_node]) {
                pq.push({cur_dist + tar_dist, tar_node});
            }
        }
    }

    return preprocess.combine(input, stations, covered);
}

/// @brief `calculate_score` ile ayni sonucu, dijkstra yerine onceden hesaplanmis uzakliklarla bulur. 
/// @brief O(nodec * stationc)
/// @brief Normalde O(n log n)'in O(nodec * stationc)'den daha iyi calismasini bekleriz, ama bu version heap'in sabit
/// @brief faktorunden kurtuldugu icin daha avantajlidir.  
/// @param stations'in const kalmasinin sebebi, initializer list'lerle cagrilabilir olmasi (test edilebilirlik)
inline double calculate_score_fast(Input& input, Preprocess& preprocess, const std::vector<int>& stations) {
    // std::cerr << "Calculating the score right now..." << std::endl;
    
    assert(input.stationc <= input.candidatec);
    assert(stations.size() == input.stationc);

    // her dugumun en yakin istasyona uzakligi
    std::vector<double> per_node(input.nodec, std::numeric_limits<double>::infinity());
    for (int station : stations) {
        int id = input.to_id[station];
        assert(id != -1);
        for (int tar_node = 0; tar_node < input.nodec; tar_node++) {
            per_node[tar_node] = std::min(per_node[tar_node], preprocess.dist[id][tar_node]);
        }
    }

    double covered = 0;
    for (int tar_node = 0; tar_node < input.nodec; tar_node++) {
        covered += input.capacity.weight[tar_node] * std::exp2(-per_node[tar_node] / input.capacity.half_dist);
    }

    // std::cerr << "Calculated the score." << std::endl;
    return preprocess.combine(input, stations, covered);
}

struct Configuration {
    std::vector<int> chosen;
    double score = -std::numeric_limits<double>::infinity();
    Configuration() {}
    Configuration(const std::vector<int>& chosen_, double score_) {
        chosen = chosen_;
        score = score_;
    }
    friend bool operator<(const Configuration& lhs, const Configuration& rhs) {
        return lhs.score < rhs.score;
    }
};

// stationc = 1 ozel durumu icin cozum.
struct Solution_k1 {
    Configuration best;
    // `Input` `std::move` ile verilmeli.
    // Sorun klonlamanin hafiza maliyeti degil, zaman maliyeti.
    Solution_k1(Input input) {
        assert(input.stationc == 1);
        auto preprocess = Preprocess(input);
        for (int candidate : input.candidates) {
            double current_score = calculate_score_fast(input, preprocess, {candidate});
            best = std::max(best, Configuration({candidate}, current_score));
        }
    }
};

// Simulated annealing icin durum.
// durumun enerjisine karar vermek icin calculate_score veya calculate_score_fast kullaniriz.
struct State {
    std::vector<int> chosen;
    std::vector<int> not_chosen;
    State() {} // bos durum olusturabilmek icin
    State(std::vector<int>& a, std::vector<int>& b) {
        chosen = a;
        not_chosen = b;
    }
    static State from_input(Input& input) { // baslangic durumu
        assert(input.stationc <= input.candidatec);
        std::vector<int> a, b;
        for (int i = 0; i < input.stationc; i++) {
            a.push_back(input.candidates[i]);
        }
        for (int i = input.stationc; i < input.candidatec; i++) {
            b.push_back(input.candidates[i]);
        }
        return State(a, b);
    }
    State next() {
        State nxt = State(*this);
        std::uniform_int_distribution<int> from1(0, chosen.size() - 1);
        std::uniform_int_distribution<int> from2(0, not_chosen.size() - 1);
        std::swap(nxt.chosen[from1(rng)], nxt.not_chosen[from2(rng)]);
        return nxt;
    }
};

/// @brief Probabiliy acceptance function.
/// @brief Detaylar icin: https://cp-algorithms.com/num_methods/simulated_annealing.html
/// @param diff sonraki_durum - simdiki_durum olmali.
bool PAF(double diff, double temperature) {
    double prob = exp(diff/temperature); 
    if (prob > 1) return true;
    std::bernoulli_distribution rand(prob);
    return rand(rng);
}

// Simulated annealing kullanir.
struct SolutionGeneral {

    Configuration best;
    // `Input` `std::move` ile verilmeli.
    // Sorun klonlamanin hafiza maliyeti degil, zaman maliyeti.
    SolutionGeneral(Input input) {
        std::cerr << "Algorithm started to work." << std::endl;
        auto preprocess = Preprocess(input);
        auto state = State::from_input(input);
        double T = 3;
        double u = 1.0 - 1e-4;
        double cur_energy = calculate_score_fast(input, preprocess, state.chosen);
        double best_energy = cur_energy;
        State best_state = state;
        State nxt;
        while (T > 0.001) {
            nxt = state.next();
            double nxt_energy = calculate_score_fast(input, preprocess, nxt.chosen);
            if (nxt_energy > best_energy) {
                best_energy = nxt_energy;
                best_state = nxt;
            }
            if (nxt_energy > cur_energy or PAF(nxt_energy - cur_energy, T)) {
                state = nxt;
                cur_energy = nxt_energy;
            }
            T *= u;
        }
        best = Configuration(best_state.chosen, best_energy);
        std::cerr << "Algorithm is over." << std::endl;

    }
};
