#pragma once

#include <iostream>
#include <vector>

// node id'lerini 0 indeksli alir.
// graf tek yonludur. 
struct Input {
    int nodec, edgec, weightc, candidatec, stationc;
    std::vector<std::vector<std::pair<int, double>>> adj;
    std::vector<std::vector<std::pair<int, double>>> inv;
    std::vector<std::pair<double, std::vector<double>>> weights;   // her bir vektor once yarilanma mesafesi sonra da her bir dugum icin agirliklari tutar
    std::pair<double, std::vector<double>> capacity;
    std::vector<int> candidates;

    Input() {
        std::cin >> nodec >> edgec >> weightc >> candidatec >> stationc;
        
        weights.assign(weightc, {});
        for (int cur_weight = 0; cur_weight < weightc; cur_weight++) {
            double lambda_c;
            std::cin >> lambda_c;
            weights[cur_weight].first = lambda_c;
            for (int cur_node = 0; cur_node < nodec; cur_node++) {
                double w;
                std::cin >> w;
                weights[cur_weight].second.push_back(w);
            }
        }

        {
            double lambda_c;
            std::cin >> lambda_c;
            capacity.first = lambda_c;
            for (int cur_node = 0; cur_node < nodec; cur_node++) {
                double w;
                std::cin >> w;
                capacity.second.push_back(w);
            }
        }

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
        for (int candidate_num = 0; candidate_num < candidatec; candidate_num++) {
            std::cin >> candidates[candidate_num];
        }
    }
};