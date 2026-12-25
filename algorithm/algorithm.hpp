#include "input.hpp"
#include "preprocess.hpp"
#include <vector>
#include <cassert>
#include <utility>

template <typename T>
using PQ = std::priority_queue<T, std::vector<T>, std::greater<T>>;

/// @brief Her bir aday dugumu hesaba katarak konfigurasyonun puanini hesapla. Yaptigi asil onemli islem, her bir dugum icin bir kez sayilan bir ozellik
/// @brief olan kapasiteyi hesaplamak.
/// @param input Input tipinde oge. Girdinin kendisi.
/// @param preprocess Her bir aday dugumun basit skorunun islenmis hali.
/// @param stations Secilen dugumler, yani istasyonlar.
/// @return Yazilacak skor.
// Her bir secilen istasyondan multisource dijkstra baslatilir. dijkstra baslatilir. 
double calculate_score(Input& input, Preprocess& preprocess, const std::vector<int>& stations) {
    assert(input.stationc <= input.candidatec);
    assert(stations.size() == input.stationc);

    double total = 0;

    PQ<std::pair<double, int>> pq;
    for (int i : stations) {
        pq.push({0, i});
    }
    std::vector<bool> visited(input.nodec);
    while (pq.size()) {
        auto [cur_dist, cur_node] = pq.top();
        pq.pop();
        if (visited[cur_node]) continue;
        visited[cur_node] = true;

        total += input.capacity.second[cur_node] * std::exp2(-cur_dist / input.capacity.first);
        for (auto [tar_node, tar_dist] : input.inv[cur_node]) {
            if (!visited[tar_node]){
                pq.push({tar_dist + cur_dist, tar_node});
            }
        }
    }
    
    for (int station : stations) {
        total += preprocess.score[station];
    }

    return total;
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
    friend bool operator<(Configuration& lhs, Configuration& rhs) {
        return lhs.score < rhs.score;
    }
    friend bool operator<(const Configuration& lhs, const Configuration& rhs) {
        return lhs.score < rhs.score;
    }
};

// stationc = 1 ozel durumu icin cozum. 
struct Solution_k1 {
    // `Input` `std::move` ile verilmeli. 
    // Sorun klonlamanin hafiza maliyeti degil, zaman maliyeti. 
    Configuration best;
    Solution_k1(Input input) {
        assert(input.stationc == 1);
        auto preprocess = Preprocess(input);
        for (int candidate : input.candidates) {
            double current_score = calculate_score(input, preprocess, {candidate});
            best = std::max(best, Configuration({candidate}, current_score));
        }
    }
};
