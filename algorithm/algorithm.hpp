#pragma once

#include "input.hpp"
#include "preprocess.hpp"
#include <algorithm>
#include <cassert>
#include <cmath>
#include <limits>
#include <utility>
#include <vector>

/// @brief Her bir aday dugumu hesaba katarak konfigurasyonun puanini hesaplar. Yaptigi asil onemli islem, her bir dugum icin
/// @brief bir kez sayilan bir ozellik olan kapasiteyi hesaplamak. Istasyonlardan multisource dijkstra baslatir.
/// @brief Yavastir, `calculate_score_fast`'in dogrulugunu test etmek icin tutulur.
/// @param input Input tipinde oge. Girdinin kendisi.
/// @param preprocess Her bir aday dugumun basit skorunun islenmis hali.
/// @param stations Secilen dugumler, yani istasyonlar.
/// @return 0-100 arasi skor.
inline double calculate_score(const Input& input, const Preprocess& preprocess, const std::vector<int>& stations) {
    assert(input.stationc <= input.candidatec);
    assert(std::ssize(stations) == input.stationc);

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

/// @brief `calculate_score` ile ayni sonucu, dijkstra yerine onceden hesaplanmis uzakliklarla bulur. O(nodec * stationc)
inline double calculate_score_fast(const Input& input, const Preprocess& preprocess, const std::vector<int>& stations) {
    assert(input.stationc <= input.candidatec);
    assert(std::ssize(stations) == input.stationc);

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

    return preprocess.combine(input, stations, covered);
}

struct Configuration {
    std::vector<int> chosen;
    double score = -std::numeric_limits<double>::infinity();
    Configuration() {}
    // skor sonradan yerine yazilmali.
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
