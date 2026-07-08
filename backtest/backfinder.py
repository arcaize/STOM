
import re
import sys
import time
import sqlite3
import pandas as pd
from traceback import format_exc
from utility.static_method.static_datetime import now, str_ymdhms
from utility.settings.setting_base import DB_STRATEGY, DB_BACKTEST, UI_NUM


BF_CHUNK_ROWS = 1000
BF_PROGRESS_ROWS = 500
BF_SQL_CHUNKSIZE = 2000
BF_PATCH_SENTINEL = 'CODEX_BACKFINDER_SAFE_CHUNK_V1'


class BackFinder:
    """백파인더를 실행하는 클래스입니다.
    전략의 tickcols와 tickdata를 검증합니다."""
    def __init__(self, sc, wq, sq, tq, lq, beq_list, dict_set, market_infos, avgtime, startday, endday,
                 starttime, endtime, buystg_name, back_count):
        self.shared_cnt   = sc
        self.wq           = wq
        self.sq           = sq
        self.tq           = tq
        self.lq           = lq
        self.beq_list     = beq_list
        self.market_info  = market_infos[1]
        self.dict_set     = dict_set
        self.avgtime      = int(avgtime)
        self.startday     = int(startday)
        self.endday       = int(endday)
        self.starttime    = int(starttime)
        self.endtime      = int(endtime)
        self.buystg_name  = buystg_name
        self.back_count   = back_count
        self.backname     = '백파인더'

        self.start_time = now()
        try:
            self._start()
        except SystemExit:
            sys.exit()
        except Exception:
            self.wq.put((UI_NUM['시스템로그'], format_exc()))
            self._sys_exit(True)

    def _start(self):
        """백파인더를 시작합니다."""
        con = sqlite3.connect(DB_STRATEGY)
        dfb = pd.read_sql(f"SELECT * FROM {self.market_info['전략구분']}_buy", con).set_index('index')
        con.close()

        buystg = dfb['전략코드'][self.buystg_name]
        cols_match = re.search(r"self\.tickcols\s*=\s*\[(.*?)]", buystg, re.DOTALL)
        data_match = re.search(r"self\.tickdata\s*=\s*\[(.*?)]", buystg, re.DOTALL)
        if cols_match and data_match:
            cols_text  = cols_match.group(1)
            data_text  = data_match.group(1)
            data_text  = re.findall(r'([^(,\s]+(?:\([^)]*\))?)', data_text)
            cols_count = len(re.findall(r"'[^']*'", cols_text)) + len(re.findall(r'"[^"]*"', cols_text))
            data_count = len([x for x in data_text if x.strip()])
            if cols_count != data_count:
                self.wq.put((UI_NUM['백테스트'], 'self.tickcols의 개수와 self.tickdata의 개수가 일치하지 않습니다.'))
                self._sys_exit(True)
        else:
            self.wq.put((UI_NUM['백테스트'], f'선택된 전략이 {self.backname} 전략이 아닙니다.'))
            self._sys_exit(True)

        self.wq.put((UI_NUM['백테스트'], f'{self.backname} START'))
        self.shared_cnt.value = 0
        data = ('백테정보', self.avgtime, self.startday, self.endday, self.starttime, self.endtime, buystg, 2)
        for q in self.beq_list:
            q.put(data)

        bc = 0
        index = 0
        complete = False
        chunk_count = 0
        back_chunk = {}
        save_time = str_ymdhms()
        final_table = f"{self.market_info['전략구분']}_bf_{self.buystg_name}_{save_time}"
        partial_table = f'{final_table}__partial'
        con = sqlite3.connect(DB_BACKTEST)
        while True:
            data = self.tq.get()
            if data[0] == '백파결과':
                _, data1, data2 = data
                back_chunk[index] = dict(zip(data1, data2))
                index += 1
                if len(back_chunk) >= BF_CHUNK_ROWS:
                    chunk_count += self._save_back_chunk(con, partial_table, back_chunk)
                if index % BF_PROGRESS_ROWS == 0:
                    self._log_progress(index, chunk_count, bc, partial_table)

            elif data == '백테완료':
                bc += 1
                self._log_progress(index, chunk_count, bc, partial_table)
                if bc == self.back_count:
                    complete = True

            elif data == '백테중지':
                chunk_count += self._save_back_chunk(con, partial_table, back_chunk)
                con.close()
                self._sys_exit(True)

            if complete and self.tq.empty():
                break

        if index:
            chunk_count += self._save_back_chunk(con, partial_table, back_chunk)
            con.execute(
                f'ALTER TABLE {self._quote_table(partial_table)} RENAME TO {self._quote_table(final_table)}'
            )
            con.commit()
            con.close()
            self.wq.put((
                UI_NUM['백테스트'],
                f'{self.backname} 결과값 저장 완료 rows={index:,} chunks={chunk_count} table={final_table}'
            ))
        else:
            con.close()
            self.wq.put((UI_NUM['백테스트'], '조건을 만족하는 종목이 없어 결과를 표시할 수 없습니다.'))

        self.sq.put(f'{self.backname}를 완료하였습니다.')
        self.wq.put((UI_NUM['백테스트'], f'{self.backname} 소요시간 {now() - self.start_time}'))
        if self.dict_set['스톰라이브']: self.lq.put(self.backname)
        self._sys_exit(False)

    @staticmethod
    def _quote_table(table_name):
        """SQLite table identifier quoting. CODEX_BACKFINDER_SAFE_CHUNK_V1"""
        return '"' + table_name.replace('"', '""') + '"'

    @staticmethod
    def _save_back_chunk(con, table_name, back_chunk):
        """현재 chunk를 저장하고 메모리 버퍼를 비웁니다. CODEX_BACKFINDER_SAFE_CHUNK_V1"""
        if not back_chunk:
            return 0
        df = pd.DataFrame.from_dict(back_chunk, orient='index')
        df.to_sql(table_name, con, if_exists='append', chunksize=BF_SQL_CHUNKSIZE)
        con.commit()
        back_chunk.clear()
        return 1

    def _log_progress(self, rows, chunks, workers_done, partial_table):
        """백파인더 진행상태만 요약 출력합니다. CODEX_BACKFINDER_SAFE_CHUNK_V1"""
        self.wq.put((
            UI_NUM['백테스트'],
            f'{self.backname} 진행 rows={rows:,} chunks={chunks} '
            f'workers={workers_done}/{self.back_count} elapsed={now() - self.start_time} partial={partial_table}'
        ))

    def _sys_exit(self, cancel):
        """시스템을 종료합니다."""
        if cancel:
            self.wq.put((UI_NUM['백테스트'], f'{self.backname} STOP'))
        else:
            self.wq.put((UI_NUM['백테스트'], f'{self.backname} COMPLETE'))
        time.sleep(1)
        sys.exit()
