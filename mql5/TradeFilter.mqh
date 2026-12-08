//+------------------------------------------------------------------+
//| TradeFilter.mqh - SefaStack native tree filter (no ONNX)         |
//|                                                                  |
//| Evaluates the trained LightGBM tree ensemble directly in MQL5.   |
//| Reuses TradeLogger.mqh's TL_Features() so training and live      |
//| features are IDENTICAL.                                          |
//|                                                                  |
//| Usage in an EA:                                                  |
//|   #include <TradeFilter.mqh>                                     |
//|   OnInit(): TF_Init(_Symbol, _Period) must return true.          |
//|   Before sending an entry: if(!TF_Allow(dir)) skip the signal.   |
//|   OnDeinit(): TF_Deinit().                                       |
//|                                                                  |
//| The filter only gates NEW entries. Never use it for exits,       |
//| stops or closes. On any error it blocks entries by default.      |
//+------------------------------------------------------------------+
#ifndef SEFASTACK_TRADEFILTER_MQH
#define SEFASTACK_TRADEFILTER_MQH

#property strict
#include <TradeLogger.mqh>
#include <TradeFilterConfig.mqh>

// Tree model file (Common Files folder). The generated TradeFilterConfig.mqh
// defines TF_TREE_FILE with a unique per-run name (<symbol>_<timeframe>_...).
// This fallback only fires when that config is missing or out of date; it points
// at a name that should not exist so the error message is self-explanatory.
#ifndef TF_TREE_FILE
#define TF_TREE_FILE "UPDATE_CONFIG_TF_TREE_FILE_MISSING"
#endif

struct TF_Node
  {
   int    feature;     // split feature index, or -1 for a leaf
   double threshold;   // split threshold (go left if value <= threshold)
   int    left;        // left child node index
   int    right;       // right child node index
   double value;       // leaf value (raw score)
  };

TF_Node tf_nodes[];
int      tf_roots[];
int      tf_nTrees = 0;
bool     tf_loaded = false;
bool     tf_allow_unfiltered = false;
bool     tf_log = true;
int      tf_model_index = -1;   // index into TF_MODELS[] (multi-symbol), -1 = single
double   tf_threshold = 0.0;    // active model's threshold

// Apply-results inputs (V2 simple rules). TF_Mode: 0 = smart model, 1 = rules.
// A rule is one threshold condition on a logger feature slot (0..17), applied to
// a single direction (1 = long, -1 = short). TF_RxFeature = -1 disables that rule.
input int    TF_Mode = 0;
input int    TF_R1Feature = -1;
input int    TF_R1Dir = 1;
input int    TF_R1Op = 1;          // 0 = <=, 1 = >=
input double TF_R1Threshold = 0.0;
input int    TF_R2Feature = -1;
input int    TF_R2Dir = 1;
input int    TF_R2Op = 1;
input double TF_R2Threshold = 0.0;

// Accept the model symbol, or the model symbol plus a broker suffix in EITHER
// direction (e.g. XAUUSDm model on a XAUUSD chart, or EURUSD model on a EURUSDm
// chart). Broker suffixes like "m", "a", ".m", "-m" are price-neutral: they
// change contract specs, not the price series the features are computed from.
bool TF_SymbolMatch(const string chartSymbol, const string modelSymbol)
  {
   if(chartSymbol == modelSymbol)
      return true;
   int a = StringLen(modelSymbol);
   int b = StringLen(chartSymbol);
   if(a <= 0 || b <= 0)
      return false;
   if(b > a)
      return (StringSubstr(chartSymbol, 0, a) == modelSymbol);  // chart = model + suffix
   if(a > b)
      return (StringSubstr(modelSymbol, 0, b) == chartSymbol);  // model = chart + suffix
   return false;
  }

// Load the tree ensemble from the Common Files folder.
bool TF_LoadModel(const string filename)
  {
   int h = FileOpen(filename, FILE_READ | FILE_ANSI | FILE_COMMON);
   if(h == INVALID_HANDLE)
      return false;

   int nTrees = (int)StringToInteger(FileReadString(h));
   int nNodes = (int)StringToInteger(FileReadString(h));
   if(nTrees <= 0 || nNodes <= 0 || nTrees > 10000 || nNodes > 200000)
     {
      FileClose(h);
      return false;
     }

   ArrayResize(tf_roots, nTrees);
   for(int i = 0; i < nTrees; i++)
      tf_roots[i] = (int)StringToInteger(FileReadString(h));

   ArrayResize(tf_nodes, nNodes);
   for(int i = 0; i < nNodes; i++)
     {
      tf_nodes[i].feature   = (int)StringToInteger(FileReadString(h));
      tf_nodes[i].threshold = StringToDouble(FileReadString(h));
      tf_nodes[i].left      = (int)StringToInteger(FileReadString(h));
      tf_nodes[i].right     = (int)StringToInteger(FileReadString(h));
      tf_nodes[i].value     = StringToDouble(FileReadString(h));
     }

   FileClose(h);
   tf_nTrees = nTrees;
   return true;
  }

// Load the model and verify symbol, timeframe and feature version.
// Multi-symbol: when TradeFilterConfig.mqh defines TF_MODELS[] + TF_MODEL_COUNT,
// the matching symbol's model is selected at runtime. Otherwise the single-symbol
// TF_SYMBOL / TF_TREE_FILE / TF_THRESHOLD macros are used (backward compatible).
bool TF_Init(const string symbol, ENUM_TIMEFRAMES tf, bool allowUnfilteredOnError = false)
  {
   tf_allow_unfiltered = allowUnfilteredOnError;
   tf_loaded = false;
   tf_model_index = -1;
   tf_threshold = 0.0;

   string active_symbol = "";
   string tree_file = "";

   #ifdef TF_MODEL_COUNT
      for(int i = 0; i < TF_MODEL_COUNT; i++)
        {
         if(TF_SymbolMatch(symbol, TF_MODELS[i].symbol))
           {
            tf_model_index = i;
            active_symbol = TF_MODELS[i].symbol;
            tree_file = TF_MODELS[i].tree_file;
            tf_threshold = TF_MODELS[i].threshold;
            break;
           }
        }
      if(tf_model_index < 0)
        {
         PrintFormat("TradeFilter: no model for %s - %s entries.",
                     symbol, tf_allow_unfiltered ? "allowing (unfiltered opt-in)" : "blocking");
         return(tf_allow_unfiltered);
        }
   #else
      if(!TF_SymbolMatch(symbol, TF_SYMBOL))
        {
         PrintFormat("TradeFilter: symbol mismatch (chart %s, model %s). Blocking.", symbol, TF_SYMBOL);
         return(false);
        }
      active_symbol = TF_SYMBOL;
      tree_file = TF_TREE_FILE;
      tf_threshold = TF_THRESHOLD;
   #endif

   if(tf != TF_TIMEFRAME)
     {
      PrintFormat("TradeFilter: timeframe mismatch (chart %s, model %s). Blocking.",
                  EnumToString(tf), EnumToString((ENUM_TIMEFRAMES)TF_TIMEFRAME));
      return(false);
     }
   // v4 and v5 share the same 18 filter features; v5 only added log metadata
   // (position_id, initial_risk). Both are compatible with the v5 logger.
   if(TF_FEATURE_VERSION != "v4" && TF_FEATURE_VERSION != "v5")
     {
      PrintFormat("TradeFilter: feature version mismatch (logger %s, model %s). Blocking.",
                  TL_FEATURE_VERSION, TF_FEATURE_VERSION);
      return(false);
     }

   // Reuse the logger feature function (same handles, same last-closed-bar timing).
   if(!TL_Init(symbol, tf))
     {
      Print("TradeFilter: TL_Init failed. Blocking.");
      return(false);
     }

   if(TF_Mode == 0)
     {
      if(!FileIsExist(tree_file, FILE_COMMON))
        {
         PrintFormat("TradeFilter: %s not found in Common Files. Blocking.", tree_file);
         return(false);
        }
      if(!TF_LoadModel(tree_file))
        {
         PrintFormat("TradeFilter: could not load %s. Blocking.", tree_file);
         return(false);
        }
      PrintFormat("TradeFilter: model loaded (%s, %s, threshold %.4f, %d trees).",
                  active_symbol, EnumToString((ENUM_TIMEFRAMES)TF_TIMEFRAME), tf_threshold, tf_nTrees);
     }
   else
      Print("TradeFilter: simple rules mode (TF_Mode=1).");

   tf_loaded = true;
   return(true);
  }

// Evaluate the tree ensemble and return the win probability, or -1 on error.
double TF_Score(int direction)
  {
   if(!tf_loaded)
      return(-1.0);

   double f[TL_N];
   if(!TL_Features(direction, f))
      return(-1.0);

   // Build the model input vector (direction first, then selected features).
   double model_input[];
   ArrayResize(model_input, TF_N_INPUT);
   ArrayInitialize(model_input, 0.0);
   model_input[TF_DIR_INDEX] = (double)direction;
   for(int slot = 0; slot < TL_N; slot++)
     {
      int idx = TF_SLOT_TO_INDEX[slot];
      if(idx >= 0)
         model_input[idx] = f[slot];
     }

   // Walk every tree and sum the leaf scores.
   double score = 0.0;
   for(int t = 0; t < tf_nTrees; t++)
     {
      int node = tf_roots[t];
      while(tf_nodes[node].feature >= 0)
        {
         if(model_input[tf_nodes[node].feature] <= tf_nodes[node].threshold)
            node = tf_nodes[node].left;
         else
            node = tf_nodes[node].right;
        }
      score += tf_nodes[node].value;
     }

   // Logistic sigmoid -> win probability.
   double winProb = 1.0 / (1.0 + MathExp(-score));
   return winProb;
  }

// Simple tree-path attribution: each tree's leaf score is split equally among the
// features on that tree's decision path, summed over all trees. This is a rough
// "why" for a decision - it is not full SHAP, but it names the features that were
// on the path. Logs the top contributors.
void TF_Explain(const int direction, const int count = 3)
  {
   double f[TL_N];
   if(!TL_Features(direction, f))
      return;

   double model_input[];
   ArrayResize(model_input, TF_N_INPUT);
   ArrayInitialize(model_input, 0.0);
   model_input[TF_DIR_INDEX] = (double)direction;
   for(int slot = 0; slot < TL_N; slot++)
     {
      int idx = TF_SLOT_TO_INDEX[slot];
      if(idx >= 0)
         model_input[idx] = f[slot];
     }

   double contrib[];
   ArrayResize(contrib, TF_N_INPUT);
   ArrayInitialize(contrib, 0.0);

   for(int t = 0; t < tf_nTrees; t++)
     {
      int node = tf_roots[t];
      int path[];
      ArrayResize(path, 0);
      while(tf_nodes[node].feature >= 0)
        {
         int feat = tf_nodes[node].feature;
         int n = ArraySize(path);
         ArrayResize(path, n + 1);
         path[n] = feat;
         node = (model_input[feat] <= tf_nodes[node].threshold) ? tf_nodes[node].left : tf_nodes[node].right;
        }
      double leaf = tf_nodes[node].value;
      int np = ArraySize(path);
      if(np > 0)
        {
         double share = leaf / np;
         for(int i = 0; i < np; i++)
            contrib[path[i]] += share;
        }
     }

   string top_names[];
   double top_vals[];
   ArrayResize(top_names, count);
   ArrayResize(top_vals, count);
   ArrayInitialize(top_vals, 0.0);
   for(int i = 0; i < count; i++)
      top_names[i] = "";

   for(int idx = 0; idx < TF_N_INPUT; idx++)
     {
      double a = MathAbs(contrib[idx]);
      for(int i = 0; i < count; i++)
        {
         if(top_names[i] == "" || a > MathAbs(top_vals[i]))
           {
            for(int j = count - 1; j > i; j--)
              {
               top_names[j] = top_names[j - 1];
               top_vals[j] = top_vals[j - 1];
              }
            top_names[i] = TF_FEATURES[idx];
            top_vals[i] = contrib[idx];
            break;
           }
        }
     }

   string line = "";
   for(int i = 0; i < count; i++)
     {
      if(top_names[i] == "")
         break;
      if(StringLen(line) > 0)
         line += ", ";
      line += top_names[i] + "=" + DoubleToString(top_vals[i], 4);
     }
   if(StringLen(line) > 0)
      PrintFormat("TradeFilter: top drivers: %s", line);
  }

// Rule-mode helper: one threshold condition on a logger feature slot.
bool TF_RulePass(const int feature, const int op, const double threshold, const double &f[])
  {
   if(feature < 0 || feature >= TL_N)
      return(true);
   double v = f[feature];
   return(op == 1 ? v >= threshold : v <= threshold);
  }

// Rule mode: keep the entry only if every active rule passes for its direction.
bool TF_AllowRules(const int direction)
  {
   double f[TL_N];
   if(!TL_Features(direction, f))
     {
      if(tf_log)
         PrintFormat("TradeFilter: features unavailable; %s entries.",
                     tf_allow_unfiltered ? "allowing (unfiltered opt-in)" : "blocking");
      return(tf_allow_unfiltered);
     }
   if(TF_R1Feature >= 0 && direction == TF_R1Dir && !TF_RulePass(TF_R1Feature, TF_R1Op, TF_R1Threshold, f))
     {
      if(tf_log)
         PrintFormat("TradeFilter: dir=%+d blocked by rule 1 (slot %d).", direction, TF_R1Feature);
      return(false);
     }
   if(TF_R2Feature >= 0 && direction == TF_R2Dir && !TF_RulePass(TF_R2Feature, TF_R2Op, TF_R2Threshold, f))
     {
      if(tf_log)
         PrintFormat("TradeFilter: dir=%+d blocked by rule 2 (slot %d).", direction, TF_R2Feature);
      return(false);
     }
   if(tf_log)
      PrintFormat("TradeFilter: dir=%+d rules ALLOW.", direction);
   return(true);
  }

// Decide whether to allow an entry in the given direction.
// Returns true to allow, false to skip. Never blocks exits/stops.
bool TF_Allow(int direction)
  {
   if(TF_Mode == 1)
      return TF_AllowRules(direction);
   double score = TF_Score(direction);
   if(score < 0.0)
     {
      if(tf_log)
         PrintFormat("TradeFilter: score unavailable; %s entries.",
                     tf_allow_unfiltered ? "allowing (unfiltered opt-in)" : "blocking");
      return tf_allow_unfiltered;
     }
   bool allow = (score >= tf_threshold);
   if(tf_log)
     {
      PrintFormat("TradeFilter: dir=%+d score=%.5f %s", direction, score,
                  allow ? "ALLOW" : "SKIP");
      if(!allow)
         TF_Explain(direction);
     }
   return allow;
  }

void TF_Deinit()
  {
   tf_loaded = false;
  }

#endif
