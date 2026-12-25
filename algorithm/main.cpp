#include <iostream>
#include <vector>
using namespace std;

// node id'lerini 0 indeksli alir.
// graf tek yonludur. 
struct Input {
    int nodec, edgec;
    vector<vector<int>> adj;
    vector<double> weights;
    Input() {
        std::cin >> nodec >> edgec;
        
        weights.assign(nodec, 0);
        for (int cur_node = 0; cur_node < nodec; cur_node++) {
            double w;
            cin >> w;
        }

        adj.resize(nodec, {});
        for (int cur_edge = 0; cur_edge < edgec; edgec++) {
            int from, to;
            std::cin >> from >> to;
            adj[from].push_back(to);
        }
    }
};

int main() {

}
