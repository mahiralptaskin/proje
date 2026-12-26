#pragma once

#include <cassert>
#include <cmath>
#include <iostream>
#include <utility>
#include <vector>

// Puana etki eden tek bir etken (trafik, nufus, trafo, ceza, kapsama...).
struct Factor {
    double half_dist;             // yarilanma mesafesi: etki, her half_dist metrede yariya iner
    double percent;               // etkenin puandaki yuzdesi. negatifse etken cezadir
    std::vector<double> weight;   // her bir dugumun agirligi

    Factor() {}
    /// @brief Etkeni "yarilanma_mesafesi yuzde w_0 w_1 ... w_(n-1)" seklinde okur.
    Factor(int nodec) {
        std::cin >> half_dist >> percent;
        weight.resize(nodec);
        for (double& w : weight) {
            std::cin >> w;
        }
    }
};

// node id'lerini 0 indeksli alir.
// graf yonludur ve kenarlari agirliklidir (metre).
struct Input {
    int nodec, edgec, weightc, candidatec, stationc;
    std::vector<std::vector<std::pair<int, double>>> adj;
    std::vector<std::vector<std::pair<int, double>>> inv;
    std::vector<Factor> weights;    // her istasyon icin ayri ayri sayilan etkenler
    Factor capacity;                // kapsama: her dugum, yalnizca en yakin istasyonu icin bir kez sayilir
    std::vector<int> candidates;
    std::vector<int> to_id;         // dugum -> candidates icindeki sirasi. aday degilse -1

    Input() {
        std::cin >> nodec >> edgec >> weightc >> candidatec >> stationc;

        for (int cur_weight = 0; cur_weight < weightc; cur_weight++) {
            weights.push_back(Factor(nodec));
        }
        capacity = Factor(nodec);

        // yuzdelerin toplami 100 olmali. cezalar mutlak degerleriyle sayilir.
        double percent_sum = std::abs(capacity.percent);
        for (const Factor& factor : weights) {
            percent_sum += std::abs(factor.percent);
        }
        assert(std::abs(percent_sum - 100) < 1e-6);
        assert(capacity.percent >= 0);

        adj.assign(nodec, {});
        inv.assign(nodec, {});
        for (int cur_edge = 0; cur_edge < edgec; cur_edge++) {
            int from, to;
            double dist;
            std::cin >> from >> to >> dist;
            adj[from].push_back({to, dist});
            inv[to].push_back({from, dist});
        }

        candidates.assign(candidatec, -1);
        to_id.assign(nodec, -1);
        for (int candidate_num = 0; candidate_num < candidatec; candidate_num++) {
            std::cin >> candidates[candidate_num];
            to_id[candidates[candidate_num]] = candidate_num;
        }
    }
};
