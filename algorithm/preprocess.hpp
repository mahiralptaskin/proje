#pragma once

#include "input.hpp"
#include <algorithm>
#include <cassert>
#include <cmath>
#include <functional>
#include <limits>
#include <queue>
#include <utility>
#include <vector>

template <typename T>
using PQ = std::priority_queue<T, std::vector<T>, std::greater<T>>;

/// @brief Degeri, alabilecegi en buyuk degere bolerek 0-1 arasina getirir.
inline double normalize(double value, double max_value) {
    return max_value > 0 ? value / max_value : 0;
}

// Istasyon kumesine bagli olmayan her seyi bir kez hesaplar.
struct Preprocess {
    std::vector<double> score;               // her adayin, kapsama haric puani (yuzdelerle carpilmis)
    std::vector<std::vector<double>> dist;   // dist[aday][dugum]: dugumden adaya en kisa yol. ulasilamiyorsa sonsuz
    double max_coverage = 0;                 // stationc istasyonun kapsamasi icin ust sinir

    Preprocess(const Input& input) {
        std::cerr << "Preprocess begin." << std::endl;
        score.assign(input.candidatec, 0);
        dist.assign(input.candidatec, std::vector<double>(input.nodec, std::numeric_limits<double>::infinity()));

        // etkenlerin 0-1'e getirilmemis toplamlari
        std::vector<std::vector<double>> raw(input.weightc, std::vector<double>(input.candidatec));
        std::vector<double> coverage(input.candidatec);      // sadece max_coverage'i hesaplamak icin. 

        // insanlar istasyona geldigi icin ters grafta calisir.
        auto dijkstra = [&](int start) -> void {
            int id = input.to_id[start];
            PQ<std::pair<double, int>> pq;
            std::vector<bool> visited(input.nodec);
            pq.push({0.0, start});
            while (pq.size()) {
                auto [cur_dist, cur_node] = pq.top();
                pq.pop();
                if (visited[cur_node]) continue;
                visited[cur_node] = true;
                dist[id][cur_node] = cur_dist;

                for (int cur_weight = 0; cur_weight < input.weightc; cur_weight++) {
                    const Factor& factor = input.weights[cur_weight];
                    raw[cur_weight][id] += factor.weight[cur_node] * std::exp2(-cur_dist / factor.half_dist);
                }
                coverage[id] += input.capacity.weight[cur_node] * std::exp2(-cur_dist / input.capacity.half_dist);

                for (auto [tar_node, tar_dist] : input.inv[cur_node]) {
                    if (!visited[tar_node]) {
                        pq.push({cur_dist + tar_dist, tar_node});
                    }
                }
            }
        };

        for (int id = 0; id < input.candidatec; id++) {
            // ayni dugum birden fazla kez adaysa yalnizca bir kez islenir.
            if (input.to_id[input.candidates[id]] == id) {
                dijkstra(input.candidates[id]);
            }
        }

        // her etken, adaylar arasindaki en buyuk degerine bolunur. ceza ters cevrilir: rakip yoksa 1, en kotu yerde 0.
        for (int cur_weight = 0; cur_weight < input.weightc; cur_weight++) {
            double percent = input.weights[cur_weight].percent;
            double max_raw = *std::max_element(raw[cur_weight].begin(), raw[cur_weight].end());
            for (int id = 0; id < input.candidatec; id++) {
                double x = normalize(raw[cur_weight][id], max_raw);
                score[id] += percent >= 0 ? percent * x : -percent * (1 - x);
            }
        }

        // bir kume, istasyonlarinin tek baslarina kapsadiklarinin toplamindan fazlasini kapsayamaz.
        std::sort(coverage.begin(), coverage.end(), std::greater<double>());
        for (int i = 0; i < std::min(input.stationc, input.candidatec); i++) {
            max_coverage += coverage[i];
        }
        
        
        std::cerr << "Preprocess finished." << std::endl;
    }

    /// @brief Kapsamayi ve istasyonlarin kendi puanlarini tek bir puanda birlestirir.
    /// @param stations Secilen dugumler, yani istasyonlar.
    /// @param covered Istasyonlarin birlikte kapsadigi, 0-1'e getirilmemis toplam agirlik.
    /// @return 0-100 arasi puan.
    double combine(const Input& input, const std::vector<int>& stations, double covered) {
        double total = 0;
        for (int station : stations) {
            assert(input.to_id[station] != -1);
            total += score[input.to_id[station]];
        }
        return total / stations.size() + input.capacity.percent * normalize(covered, max_coverage);
    }
};
