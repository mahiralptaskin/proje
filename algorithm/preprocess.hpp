#pragma once

#include "input.hpp"
#include <vector>
#include <algorithm>
#include <queue>
#include <cassert>
#include <cmath>

template <typename T>
using PQ = std::priority_queue<T, std::vector<T>, std::greater<T>>;

// Basit faktorleri preprocessleriz.
struct Preprocess {
    std::vector<double> score;
    Preprocess(Input& input) {
        score.resize(input.nodec);
        // std::cout << input.nodec << std::endl;
        auto dijkstra = [&](int start) -> double {
            double ret = 0;
            PQ<std::pair<double, int>> pq;
            std::vector<bool> visited(input.nodec);
            pq.push({0.0, start});
            while (pq.size()) {
                // std::cout << "a" << std::endl;
                auto [cur_dist, cur_node] = pq.top();
                pq.pop();
                if (visited[cur_node]) continue;
                visited[cur_node] = true;

                // her faktorun yarilanma miktari ve agirligini almak icin
                for (auto& weights : input.weights) {
                    ret += weights.second[cur_node] * std::exp2(-cur_dist / weights.first); 
                }

                for (auto [tar_node, tar_dist] : input.inv[cur_node]) {
                    if (!visited[tar_node]) {
                        pq.push({cur_dist + tar_dist, tar_node});
                    }
                }
            }

            return ret;
        };

        for (int cur_candidate : input.candidates) {
            score[cur_candidate] = dijkstra(cur_candidate);
        }
    }
};