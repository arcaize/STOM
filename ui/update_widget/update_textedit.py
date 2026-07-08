
import re
from ui.event_activate import activated_stg
from utility.settings.setting_base import UI_NUM
from ui.etcetera.process_starter import auto_back_schedule
from utility.static_method.static_etcetera import qtest_qwait
from utility.static_method.static_decorator import error_decorator
from ui.event_click.button_clicked_stg_editer import backtest_detail
from ui.event_click.button_clicked_shortcut import mnbutton_c_clicked_01
from ui.event_click.button_clicked_backtest_start import sdbutton_clicked_02
from ui.event_click.button_clicked_backtest_engine import backtest_process_kill
from utility.static_method.static_datetime import now, now_cme, str_hms, timedelta_sec
from ui.create_widget.set_style import color_fg_rt, color_fg_dk, color_fg_bt, color_bt_yl
from ui.event_click.button_clicked_database import dbbutton_clicked_08, dbbutton_clicked_09


BF_MAX_UI_TEXT_CHARS = 4000
BF_PATCH_SENTINEL = 'CODEX_BACKFINDER_SAFE_CHUNK_V1'


class UpdateTextedit:
    """텍스트 에디터 업데이트 클래스입니다.
    로그 텍스트 에디터를 업데이트하고 데이터베이스 관리를 수행합니다."""
    def __init__(self, ui):
        self.ui          = ui
        self.learn_start = 0
        self.learn_last  = 0
        self.learn_cnt   = 0
        self.db_up_start = 0
        self.db_up_last  = 0
        self.db_up_cnt   = 0
        self.data_save   = False
        self.shut_down   = False
        self.last_text   = None

    @error_decorator
    def update_texedit(self, data):
        """텍스트 에디터를 업데이트합니다.
        수신된 데이터를 기반으로 로그 텍스트 에디터에 내용을 추가합니다."""
        gubun = data[0]

        if gubun == UI_NUM['종목명데이터']:
            self.ui.dict_name.update(data[1])
            self.ui.dict_code.update(data[2])

        elif gubun == UI_NUM['사용자수식']:
            self.ui.fm_list = data[1]
            self.ui.dict_fm = data[2]
            self.ui.fm_tcnt = data[3]

        elif gubun == UI_NUM['학습로그'] and data[1].__class__ == tuple:
            self.learn_start, self.learn_last = data[1]
            self.learn_cnt = 0
            self.ui.ptn_progresBar_01.setFormat('%p%')
            self.ui.ptn_progresBar_01.setRange(0, self.learn_last)
            self.ui.ptn_progresBar_01.setValue(0)

        elif gubun == UI_NUM['DB관리'] and data[1].__class__ == tuple:
            self.db_up_start, self.db_up_last = data[1]
            self.db_up_cnt = 0
            self.ui.db_progresBarrr_01.setFormat('%p%')
            self.ui.db_progresBarrr_01.setRange(0, self.db_up_last)
            self.ui.db_progresBarrr_01.setValue(0)

        else:
            time_ = str(now())[:-3]
            text  = data[1]
            if self.last_text == text:
                return
            else:
                self.last_text = text

            if '오류' in text or '주문실패' in text or 'Traceback' in text or 'Error' in text or 'error' in text:
                self.ui.lgicon_alert = True
                text = f'<font color=#ffffa0>{text}</font>'

            text = f'[{time_}] {text}' if '</font>' not in text else f'<font color=white>[{time_}]</font> {text}'
            if gubun == UI_NUM['백테스트']:
                text = self._summarize_backtest_text(text)

            if gubun == UI_NUM['기본로그'] or (gubun == UI_NUM['DB관리'] and 'DB업데이트완료' not in text):
                self.ui.log.info(re.sub('(<([^>]+)>)', '', text))

            elif gubun == UI_NUM['시스템로그']:
                text = re.sub(r'\x1B\[[0-?]*[ -/]*[@-~]', '', text)
                self.ui.log.info(re.sub('(<([^>]+)>)', '', text))

            elif gubun == UI_NUM['백테스트'] and not self.ui.dict_set['백테스트로그기록안함']:
                self.ui.log.info(re.sub('(<([^>]+)>)', '', text))

            if gubun == UI_NUM['기본로그']:
                self.ui.log_trade_basic_textedit.append(text)
                if '리시버 시작' in text:
                    qtest_qwait(2)
                    mnbutton_c_clicked_01(self.ui, 1)
                elif '전략연산 프로세스 데이터 저장 중 ...' in text:
                    self.data_save = True
                elif '전략연산 종료' in text:
                    if self.data_save and self.ui.dict_set['디비자동관리']:
                        self._auto_database_control(1)
                    else:
                        self.shut_down = True
                elif '리시버 종료' in text:
                    if self.shut_down:
                        self._shut_down_check()
                    else:
                        self.shut_down = True
                elif '휴무 종료' in text:
                    self._shut_down_check(force=True)

            elif gubun == UI_NUM['타임로그']:
                self.ui.log_trade_error_textedit.append(text)

            elif gubun == UI_NUM['시스템로그']:
                text = re.sub(r'\x1B\[[0-?]*[ -/]*[@-~]', '', text)
                self.ui.log_system_textedit.append(text)

            elif gubun == UI_NUM['학습로그']:
                self.ui.ptn_textEdittt_01.append(text)

                if '학습 중 ...' in text:
                    self.learn_cnt += 1
                    curr_time = now()
                    left_time = curr_time - self.learn_start
                    left_secs = left_time.total_seconds()
                    remn_time = timedelta_sec(left_secs / self.learn_cnt * (self.learn_last - self.learn_cnt)) - curr_time
                    self.ui.ptn_progresBar_01.setFormat(
                        f'%p% | 경과 시간 {str(left_time)[:-3]} | 남은 시간 {str(remn_time)[:-3]}'
                    )
                    self.ui.ptn_progresBar_01.setValue(self.learn_cnt)

                if self.ui.auto_mode and '캔들분석 학습 완료' in text:
                    qtest_qwait(2)
                    _auto_learn_running(self.ui, 2)
                elif self.ui.auto_mode and '가격대분석 학습 완료' in text:
                    qtest_qwait(2)
                    _auto_learn_running(self.ui, 3)
                elif self.ui.auto_mode and '거래량분석 학습 완료' in text:
                    qtest_qwait(2)
                    _auto_learn_running(self.ui, 4)
                elif self.ui.auto_mode and '변동성분석 학습 완료' in text:
                    qtest_qwait(2)
                    _auto_learn_running(self.ui, 5)
                elif self.ui.auto_mode and '변손익분석 학습 완료' in text:
                    qtest_qwait(2)
                    _auto_learn_running(self.ui, 6)
                elif self.ui.auto_mode and '모든 분석 학습 완료' in text:
                    qtest_qwait(2)
                    if self.ui.dialog_pattern.isVisible():
                        self.ui.dialog_pattern.close()
                    self.ui.teleQ.put('모든 분석 학습 완료')
                    self.ui.windowQ.put((UI_NUM['기본로그'], '시스템 명령 실행 알림 - 모든 분석 학습 완료'))
                    self.ui.auto_mode = False
                    if self.shut_down:
                        self._shut_down_check()
                    else:
                        self.shut_down = True

            elif gubun == UI_NUM['DB관리']:
                if 'DB업데이트완료' in text:
                    self.ui.database_control = False
                else:
                    self.ui.db_textEdittttt_01.append(text)

                if '중 ...' in text:
                    self.db_up_cnt += 1
                    curr_time = now()
                    left_time = curr_time - self.db_up_start
                    left_secs = left_time.total_seconds()
                    remn_time = timedelta_sec(left_secs / self.db_up_cnt * (self.db_up_last - self.db_up_cnt)) - curr_time
                    self.ui.db_progresBarrr_01.setFormat(
                        f'%p% | 경과 시간 {str(left_time)[:-3]} | 남은 시간 {str(remn_time)[:-3]}'
                    )
                    self.ui.db_progresBarrr_01.setValue(self.db_up_cnt)

                if self.ui.auto_mode:
                    if '당일DB 데이터, 일자DB로 분리 완료' in text:
                        self._auto_database_control(2)
                    elif '당일DB 데이터, 백테DB로 추가 완료' in text:
                        self._auto_database_control(3)

            elif gubun == UI_NUM['백테엔진']:
                self.ui.be_textEditxxxx_01.append(text)
                if '백테엔진 준비 완료' in text:
                    if not self.ui.qtimer3.isActive():
                        self.ui.qtimer3.start()
                    if self.ui.auto_mode:
                        if self.ui.dialog_backengine.isVisible():
                            self.ui.dialog_backengine.close()
                        qtest_qwait(2)
                        auto_back_schedule(self.ui, 2)

            elif gubun == UI_NUM['백테스트']:
                if 'START' in text or '그리드 최적화 시작' in text:
                    self.ui.back_start_time = now()
                elif 'OPTUNA INFO' in text:
                    self.ui.optuna_current_cnt = int(text.split('현재횟수[')[1].split(']')[0])
                    self.ui.optuna_remain_cnt  = int(text.split('남은횟수[')[1].split(']')[0])

                if ('self.vars' in text and 'MERGE' not in text) or '부트스트랩' in text:
                    color = color_bt_yl
                elif '배팅금액' in text or 'OUT' in text or '결과' in text or '백테스트 시작' in text or \
                        ']단계' in text or '최적값' in text:
                    color = color_fg_rt
                elif ('AP' in text and '-' in text.split('AP')[1]) or \
                        ('수익률' in text and '-' in text.split('수익률')[1]):
                    color = color_fg_dk
                else:
                    color = color_fg_bt

                self.ui.ss_textEditttt_09.setTextColor(color)
                self.ui.ss_textEditttt_09.append(text)

                if '텍스트에디터 클리어' in text:
                    self.ui.ss_textEditttt_09.clear()

                elif '백테스트 엔진 전략연산 오류, 자동 중지 중 ...' in text:
                    backtest_process_kill(self.ui, False)

                elif 'COMPLETE' in text or 'STOP' in text:
                    if text in ('최적화O COMPLETE', '최적화OV COMPLETE', '최적화OVC COMPLETE', '최적화B COMPLETE',
                                '최적화BV COMPLETE', '최적화BVC COMPLETE'):
                        activated_stg.activated_04(self.ui)

                    if text in ('최적화OG COMPLETE', '최적화OGV COMPLETE', '최적화OGVC COMPLETE'):
                        activated_stg.activated_06(self.ui)

                    if not self.ui.dict_set['그래프띄우지않기'] and 'STOP' not in text and text not in \
                            ('백파인더 COMPLETE', '최적화OG COMPLETE', '최적화OGV COMPLETE', '최적화OGVC COMPLETE',
                             '최적화OC COMPLETE', '최적화OCV COMPLETE', '최적화OCVC COMPLETE'):
                        backtest_detail(self.ui)

                    self.ui.ssicon_alert = False
                    self.ui.main_btn_list[2].setIcon(self.ui.icon_stgs)

                    if self.ui.back_schedul:
                        qtest_qwait(3)
                        sdbutton_clicked_02(self.ui)

                    self.ui.back_start_time = None
                    self.ui.optuna_current_cnt = 0
                    self.ui.optuna_remain_cnt = 0

            elif gubun == UI_NUM['기업개요']:
                self.ui.gg_textEdittttt_01.clear()
                self.ui.gg_textEdittttt_01.append(text)

    def _auto_database_control(self, gubun):
        """데이터베이스 자동 관리를 수행합니다."""
        if gubun == 1:
            self.ui.auto_mode = True
            if self.ui.dict_set['알림소리']:
                self.ui.soundQ.put('데이터베이스 자동관리를 시작합니다.')
            if not self.ui.dialog_db.isVisible():
                self.ui.dialog_db.show()
            qtest_qwait(2)
            dbbutton_clicked_09(self.ui)
        elif gubun == 2:
            if not self.ui.dialog_db.isVisible():
                self.ui.dialog_db.show()
            qtest_qwait(2)
            dbbutton_clicked_08(self.ui)
        elif gubun == 3:
            qtest_qwait(2)
            if self.ui.dialog_db.isVisible():
                self.ui.dialog_db.close()
            self.ui.teleQ.put('데이터베이스 자동관리 완료')
            self.ui.windowQ.put((UI_NUM['기본로그'], '시스템 명령 실행 알림 - 데이터베이스 자동관리 완료'))
            if self.ui.dict_set['자동학습'] and (
                    self.ui.dict_set['캔들분석'] or self.ui.dict_set['가격대분석'] or
                    self.ui.dict_set['거래량분석'] or self.ui.dict_set['변동성분석'] or self.ui.dict_set['변손익분석']
            ):
                _auto_learn_running(self.ui, 1)
            else:
                self.ui.auto_mode = False
                if self.shut_down:
                    self._shut_down_check()
                else:
                    self.shut_down = True

    def _shut_down_check(self, force=False):
        """시스템 종료 여부를 확인합니다."""
        if self.ui.dict_set['백테스케쥴실행'] and now().weekday() == self.ui.dict_set['백테스케쥴요일']:
            if self.ui.dict_set['알림소리']:
                self.ui.soundQ.put('오늘은 백테 스케쥴러의 실행이 예약되어 있어 프로그램을 종료하지 않습니다.')
        else:
            if self.ui.dict_set['프로그램종료']:
                from PyQt5.QtCore import QTimer
                QTimer.singleShot(60 * 1000, self.ui.process_kill)
            if self.ui.dict_set['컴퓨터종료'] or (
                self.ui.dict_set['휴무컴퓨터종료'] and
                (
                    force or
                    (self.ui.market_gubun < 4 and 90000 < int(str_hms()) < 90500) or
                    (self.ui.market_gubun in (4, 8) and 93000 < int(str_hms(now_cme())) < 93500) or
                    (self.ui.market_gubun == 6 and 84500 < int(str_hms()) < 85000) or
                    (self.ui.market_gubun == 7 and 180000 < int(str_hms()) < 180500)
                )
            ):
                import os
                os.system('shutdown /s /t 300')

    @staticmethod
    def _summarize_backtest_text(text):
        """백테스트 초대형 로그를 UI/파일 로그 안전 길이로 줄입니다. CODEX_BACKFINDER_SAFE_CHUNK_V1"""
        if len(text) <= BF_MAX_UI_TEXT_CHARS:
            return text

        plain_text = re.sub('(<([^>]+)>)', '', text).replace('\r', ' ').replace('\n', ' ')
        suffix = (
            f' ... [CODEX_BACKFINDER_SAFE_CHUNK_V1 truncated backtest log '
            f'chars={len(plain_text):,} limit={BF_MAX_UI_TEXT_CHARS:,}]'
        )
        preview_len = max(0, BF_MAX_UI_TEXT_CHARS - len(suffix))
        return f'{plain_text[:preview_len]}{suffix}'


def _auto_learn_running(ui, gubun):
    """분석시스템 자동학습을 실행합니다."""
    from utility.static_method.static_etcetera import qtest_qwait
    from strategy.analyzer_volume_spike import spike_setting_load, spike_train
    from strategy.analyzer_candle_pattern import pattern_setting_load, pattern_train
    from strategy.analyzer_volume_profile import volume_setting_load, volume_profile_train
    from strategy.analyzer_volatility_pattern import volatility_setting_load, volatility_train
    from strategy.analyzer_volatility_stop_take import volatility_stop_take_setting_load, volatility_stop_take_train

    if gubun == 1:
        if not ui.dict_set['타임프레임'] and ui.dict_set['캔들분석']:
            if ui.dict_set['알림소리']:
                ui.soundQ.put('예약된 캔들분석 학습을 시작합니다.')
            if not ui.dialog_pattern.isVisible():
                ui.dialog_pattern.show()
            qtest_qwait(2)
            pattern_setting_load(ui)
            qtest_qwait(2)
            pattern_train(ui)
        else:
            _auto_learn_running(ui, 2)

    elif gubun == 2:
        if ui.dict_set['가격대분석']:
            if ui.dict_set['알림소리']:
                ui.soundQ.put('예약된 가격대분석 학습을 시작합니다.')
            qtest_qwait(2)
            volume_setting_load(ui)
            qtest_qwait(2)
            volume_profile_train(ui)
        else:
            _auto_learn_running(ui, 3)

    elif gubun == 3:
        if ui.dict_set['거래량분석']:
            if ui.dict_set['알림소리']:
                ui.soundQ.put('예약된 거래량분석 학습을 시작합니다.')
            if not ui.dialog_pattern.isVisible():
                ui.dialog_pattern.show()
            qtest_qwait(2)
            spike_setting_load(ui)
            qtest_qwait(2)
            spike_train(ui)
        else:
            _auto_learn_running(ui, 4)

    elif gubun == 4:
        if ui.dict_set['변동성분석']:
            if ui.dict_set['알림소리']:
                ui.soundQ.put('예약된 변동성분석 학습을 시작합니다.')
            if not ui.dialog_pattern.isVisible():
                ui.dialog_pattern.show()
            qtest_qwait(2)
            volatility_setting_load(ui)
            qtest_qwait(2)
            volatility_train(ui)
        else:
            _auto_learn_running(ui, 5)

    elif gubun == 5:
        if ui.dict_set['변손익분석']:
            if ui.dict_set['알림소리']:
                ui.soundQ.put('예약된 변손익분석 학습을 시작합니다.')
            if not ui.dialog_pattern.isVisible():
                ui.dialog_pattern.show()
            qtest_qwait(2)
            volatility_stop_take_setting_load(ui)
            qtest_qwait(2)
            volatility_stop_take_train(ui)
        else:
            _auto_learn_running(ui, 6)

    elif gubun == 6:
        from utility.settings.setting_base import UI_NUM
        if ui.dialog_pattern.isVisible():
            ui.dialog_pattern.close()
        ui.windowQ.put((UI_NUM['학습로그'], '모든 분석 학습 완료'))
