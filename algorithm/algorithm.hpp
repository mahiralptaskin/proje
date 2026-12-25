#include "input.hpp"
#include <vector>
#include <cassert>
#include <utility>

struct Configuration {
    vector<int> chosen;
    double score;
    Configuration() {}
    Configuration(vector<int>& chosen_, double score_) {
        chosen = chosen_;
        score = score_;
    }
};

/// @brief Her bir aday dugumu hesaba katarak konfigurasyonun puanini hesapla. Yaptigi asil onemli islem, her bir dugum icin bir kez sayilan bir ozellik
/// @brief olan kapasiteyi hesaplamak.
/// @param input Input tipinde oge. Girdinin kendisi.
/// @param preprocess Her bir aday dugumun basit skorunun islenmis hali.
/// @param stations Secilen dugumler, yani istasyonlar.
/// @return Yazilacak skor.
// Her bir secilen istasyondan multisource dijkstra baslatilir. dijkstra baslatilir. 
double calculate_score(Input& input, Preprocess& preprocess, vector<int>& stations) {
    
}

// stationc = 1 ozel durumu icin cozum. 
struct Solution_k1 {
    // `Input` `std::move` ile verilmeli. 
    // Sorun klonlamanin hafiza maliyeti degil, zaman maliyeti. 
    std::vector<int> chosen;
    Solution_k1(Input input) {
        assert(input.stationc == 1);
        int best_candidate = -1;
        double best_score = 0;
        for (int cur_candidate : input.candidates) {
            
        }

    }
};
