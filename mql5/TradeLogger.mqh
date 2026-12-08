//+------------------------------------------------------------------+
//| TradeLogger.mqh - logs entry features and outcomes for ML        |
//| Run a SINGLE backtest (not optimisation).                        |
//| v5: adds position_id + initial_risk; records DEAL_ENTRY_IN only. |
//+------------------------------------------------------------------+
#ifndef SEFASTACK_TRADELOGGER_MQH
#define SEFASTACK_TRADELOGGER_MQH

#property strict
#define TL_N 18
#define TL_FEATURE_VERSION "v5"

struct TL_Row
  {
   ulong    posId;
   datetime time;
   int      dir;
   double   risk;
   double   f[TL_N];
  };

TL_Row          tl_rows[];
int             tl_atr, tl_fast, tl_slow, tl_rsi;
int             tl_sma200, tl_stoch, tl_bb, tl_macd, tl_adx, tl_cci;
string          tl_symbol;
ENUM_TIMEFRAMES tl_tf;

bool TL_Init(const string symbol, ENUM_TIMEFRAMES tf)
  {
   tl_symbol = symbol;
   tl_tf     = tf;
   ArrayResize(tl_rows, 0);
   tl_atr  = iATR(symbol, tf, 14);
   tl_fast = iMA(symbol, tf, 20, 0, MODE_EMA, PRICE_CLOSE);
   tl_slow = iMA(symbol, tf, 50, 0, MODE_EMA, PRICE_CLOSE);
   tl_rsi  = iRSI(symbol, tf, 14, PRICE_CLOSE);
   tl_sma200 = iMA(symbol, tf, 200, 0, MODE_SMA, PRICE_CLOSE);
   tl_stoch  = iStochastic(symbol, tf, 14, 3, 3, MODE_SMA, STO_LOWHIGH);
   tl_bb     = iBands(symbol, tf, 20, 0, 2.0, PRICE_CLOSE);
   tl_macd   = iMACD(symbol, tf, 12, 26, 9, PRICE_CLOSE);
   tl_adx    = iADX(symbol, tf, 14);
   tl_cci    = iCCI(symbol, tf, 20, PRICE_TYPICAL);
   if(tl_sma200 == INVALID_HANDLE || tl_stoch == INVALID_HANDLE || tl_bb == INVALID_HANDLE ||
      tl_macd == INVALID_HANDLE || tl_adx == INVALID_HANDLE || tl_cci == INVALID_HANDLE)
      return(false);
   return(tl_atr != INVALID_HANDLE && tl_fast != INVALID_HANDLE &&
          tl_slow != INVALID_HANDLE && tl_rsi != INVALID_HANDLE);
  }

double TL_Value(int handle, int shift, int buffer = 0)
  {
   double b[1];
   if(CopyBuffer(handle, buffer, shift, 1, b) != 1)
      return(EMPTY_VALUE);
   return(b[0]);
  }

// Daily anchored VWAP (broker time) up to the last closed bar, using tick volume.
// Intraday timeframes only.
double TL_VWAP()
  {
   if(PeriodSeconds(tl_tf) >= 86400)
      return(EMPTY_VALUE);
   datetime last = iTime(tl_symbol, tl_tf, 1);
   if(last == 0)
      return(EMPTY_VALUE);
   datetime dayStart = last - (last % 86400);
   MqlRates bars[];
   int n = CopyRates(tl_symbol, tl_tf, dayStart, last, bars);
   if(n <= 0)
      return(EMPTY_VALUE);
   double pv = 0, vol = 0;
   for(int i = 0; i < n; i++)
     {
      double typical = (bars[i].high + bars[i].low + bars[i].close) / 3.0;
      pv  += typical * (double)bars[i].tick_volume;
      vol += (double)bars[i].tick_volume;
     }
   return(vol > 0 ? pv / vol : EMPTY_VALUE);
  }

// Features use the last CLOSED bar. The live filter must call this same function.
bool TL_Features(int dir, double &f[])
  {
   double atr   = TL_Value(tl_atr, 1);
   double fast  = TL_Value(tl_fast, 1);
   double slow  = TL_Value(tl_slow, 1);
   double slow5 = TL_Value(tl_slow, 6);
   double rsi   = TL_Value(tl_rsi, 1);
   double close = iClose(tl_symbol, tl_tf, 1);
   if(atr == EMPTY_VALUE || fast == EMPTY_VALUE || slow == EMPTY_VALUE ||
      slow5 == EMPTY_VALUE || rsi == EMPTY_VALUE || atr <= 0 || close <= 0)
      return(false);

   double sma200 = TL_Value(tl_sma200, 1);
   double stk    = TL_Value(tl_stoch, 1, 0);
   double std_   = TL_Value(tl_stoch, 1, 1);
   double upper  = TL_Value(tl_bb, 1, 1);
   double lower  = TL_Value(tl_bb, 1, 2);
   double macd   = TL_Value(tl_macd, 1, 0);
   double sig    = TL_Value(tl_macd, 1, 1);
   double adx    = TL_Value(tl_adx, 1, 0);
   double pdi    = TL_Value(tl_adx, 1, 1);
   double mdi    = TL_Value(tl_adx, 1, 2);
   double cci    = TL_Value(tl_cci, 1);
   double vwap   = TL_VWAP();
   if(sma200 == EMPTY_VALUE || stk == EMPTY_VALUE || std_ == EMPTY_VALUE ||
      upper == EMPTY_VALUE || lower == EMPTY_VALUE || macd == EMPTY_VALUE ||
      sig == EMPTY_VALUE || adx == EMPTY_VALUE || pdi == EMPTY_VALUE ||
      mdi == EMPTY_VALUE || cci == EMPTY_VALUE || vwap == EMPTY_VALUE || upper <= lower)
      return(false);

   MqlDateTime t;
   TimeToStruct(TimeCurrent(), t);
   double spread = SymbolInfoDouble(tl_symbol, SYMBOL_ASK) -
                   SymbolInfoDouble(tl_symbol, SYMBOL_BID);

   f[0] = atr / close;                // relative volatility
   f[1] = (close - fast) / atr;       // distance from fast EMA
   f[2] = (fast - slow) / atr;        // trend strength
   f[3] = (slow - slow5) / atr;       // slow EMA slope
   f[4] = rsi;
   f[5] = spread / atr;               // cost relative to volatility
   f[6] = t.hour;
   f[7] = t.day_of_week;
   f[8]  = (close - sma200) / atr;              // distance from SMA 200
   f[9]  = stk;                                 // stochastic %K
   f[10] = std_;                                // stochastic %D
   f[11] = (close - lower) / (upper - lower);   // Bollinger %B
   f[12] = (upper - lower) / atr;               // Bollinger width
   f[13] = (macd - sig) / atr;                  // MACD minus signal
   f[14] = adx;
   f[15] = pdi - mdi;                           // directional bias
   f[16] = cci;
   f[17] = (close - vwap) / atr;                // distance from daily VWAP
   return(true);
  }

// Call right after an entry fills, passing the deal ticket. Only DEAL_ENTRY_IN
// deals are recorded; exits must never be logged as new entries.
void TL_LogEntry(ulong deal, double initialRisk = 0.0)
  {
   if(!HistoryDealSelect(deal))
      return;
   if(HistoryDealGetInteger(deal, DEAL_ENTRY) != DEAL_ENTRY_IN)
      return;
   TL_Row r;
   r.posId = (ulong)HistoryDealGetInteger(deal, DEAL_POSITION_ID);
   r.time  = (datetime)HistoryDealGetInteger(deal, DEAL_TIME);
   r.dir   = HistoryDealGetInteger(deal, DEAL_TYPE) == DEAL_TYPE_BUY ? 1 : -1;
   r.risk  = initialRisk;
   if(!TL_Features(r.dir, r.f))
      return;
   int n = ArraySize(tl_rows);
   ArrayResize(tl_rows, n + 1, 1000);
   tl_rows[n] = r;
  }

// "PERIOD_M30" -> "M30"
string TL_TFName(ENUM_TIMEFRAMES tf)
  {
   string s = EnumToString(tf);
   if(StringFind(s, "PERIOD_") == 0)
      return StringSubstr(s, 7);
   return s;
  }

// Call from OnTester(). Writes to the terminal's CommonFiles folder.
void TL_Export(const string filename)
  {
   // Auto-name by symbol + timeframe so backtests on different instruments don't
   // overwrite each other. If the caller's name already contains the symbol, keep it.
   string sym = (tl_symbol != "") ? tl_symbol : _Symbol;
   string name = filename;
   if(StringFind(name, sym) < 0)
     {
      string base = name;
      int dot = StringFind(base, ".");
      if(dot > 0)
         base = StringSubstr(base, 0, dot);
      name = base + "_" + sym + "_" + TL_TFName(tl_tf) + ".csv";
     }
   Print("TradeLogger: exporting ", name);

   int h = FileOpen(name, FILE_WRITE | FILE_CSV | FILE_ANSI | FILE_COMMON, ',');
   if(h == INVALID_HANDLE)
     {
      Print("TradeLogger: cannot open file, error ", GetLastError());
      return;
     }
   FileWrite(h, "time", "symbol", "direction", "atr_rel", "dist_fast", "trend",
             "slope", "rsi", "spread_atr", "hour", "weekday", "dist_sma200", "stoch_k", "stoch_d", "bb_pctb", "bb_width",
             "macd_hist", "adx", "di_diff", "cci", "dist_vwap", "exit_time", "net_profit", "win", "feature_version",
             "position_id", "initial_risk");

   for(int i = 0; i < ArraySize(tl_rows); i++)
     {
      if(!HistorySelectByPosition(tl_rows[i].posId))
         continue;
      double net = 0, volIn = 0, volOut = 0;
      datetime exitTime = 0;
      for(int d = 0; d < HistoryDealsTotal(); d++)
        {
         ulong k = HistoryDealGetTicket(d);
         net += HistoryDealGetDouble(k, DEAL_PROFIT) +
                HistoryDealGetDouble(k, DEAL_SWAP) +
                HistoryDealGetDouble(k, DEAL_COMMISSION);
         if(HistoryDealGetInteger(k, DEAL_ENTRY) == DEAL_ENTRY_OUT)
           {
            datetime t = (datetime)HistoryDealGetInteger(k, DEAL_TIME);
            if(t > exitTime)
               exitTime = t;
           }
         double v = HistoryDealGetDouble(k, DEAL_VOLUME);
         if(HistoryDealGetInteger(k, DEAL_ENTRY) == DEAL_ENTRY_IN)
            volIn += v;
         else
            volOut += v;
        }
      if(volOut + 0.0000001 < volIn)
         continue;                     // still open
      FileWrite(h, TimeToString(tl_rows[i].time, TIME_DATE | TIME_SECONDS),
                tl_symbol, tl_rows[i].dir,
                DoubleToString(tl_rows[i].f[0], 8), DoubleToString(tl_rows[i].f[1], 5),
                DoubleToString(tl_rows[i].f[2], 5), DoubleToString(tl_rows[i].f[3], 5),
                DoubleToString(tl_rows[i].f[4], 2), DoubleToString(tl_rows[i].f[5], 5),
                (int)tl_rows[i].f[6], (int)tl_rows[i].f[7],
                DoubleToString(tl_rows[i].f[8], 5), DoubleToString(tl_rows[i].f[9], 2),
                DoubleToString(tl_rows[i].f[10], 2), DoubleToString(tl_rows[i].f[11], 5),
                DoubleToString(tl_rows[i].f[12], 5), DoubleToString(tl_rows[i].f[13], 5),
                DoubleToString(tl_rows[i].f[14], 2), DoubleToString(tl_rows[i].f[15], 2),
                DoubleToString(tl_rows[i].f[16], 2), DoubleToString(tl_rows[i].f[17], 5),
                TimeToString(exitTime, TIME_DATE | TIME_SECONDS),
                DoubleToString(net, 2), net > 0 ? 1 : 0, TL_FEATURE_VERSION,
                (string)tl_rows[i].posId,
                tl_rows[i].risk > 0.0 ? DoubleToString(tl_rows[i].risk, 2) : "");
     }
   FileClose(h);
  }

#endif
