
import sys
from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QApplication
from trade.base_trader import BaseTrader
from trade.restapi_lsdata import LsRestData
from utility.settings.setting_base import UI_NUM
from utility.static_method.static_numba import get_profit_stock
from utility.static_method.static_decorator import error_decorator
from utility.static_method.static_datetime import now, timedelta_sec
from utility.static_method.static_etcetera import get_hogaunit_stock


class StockTrader(BaseTrader):
    """국내 주식 트레이더 클래스입니다.
    BaseTrader를 상속받아 국내 주식 시장 주문을 실행합니다."""
    def __init__(self, qlist, dict_set, market_infos):
        app = QApplication(sys.argv)

        super().__init__(qlist, dict_set, market_infos)

        if not self.dict_set['모의투자']:
            from trade.restapi_ls import LsRestAPI, LsWebSocketTrader
            self.ls = LsRestAPI(self.windowQ, self.access_key, self.secret_key)
            self.token = self.ls.create_token()
            self.ws_thread = LsWebSocketTrader(self.market_info['마켓이름'], self.token, self.windowQ)
            self.ws_thread.signal.connect(self._convert_order_data)
            self.ws_thread.start()

        self._get_balances()

        app.exec_()

    def _get_balances(self):
        """잔고를 조회합니다."""
        if self.dict_set['모의투자']:
            yesugm = self._get_yesugm_for_paper_trading()
        else:
            yesugm = self.ls.get_balance_stock()
        self._set_yesugm_and_noti(yesugm)

    @error_decorator
    def _send_order(self, data):
        """주문을 전송합니다."""
        curr_time = now()
        if curr_time < self.order_time:
            next_time = (self.order_time - curr_time).total_seconds()
            QTimer.singleShot(int(next_time * 1000), lambda: self._send_order(data))
            return

        주문구분, 종목코드, 종목명, 주문가격, 주문수량, 원주문번호, 시그널시간, 잔고청산, 정정횟수, 수동주문유형 = data
        self._order_time_log(시그널시간)

        if 주문구분 in ('매수', '매도'):
            if 잔고청산:
                주문유형 = '시장가'
            else:
                주문유형 = self.dict_set[f'{주문구분}주문유형'] if 수동주문유형 is None else 수동주문유형

            """def order_stock(self, 종목코드, 주문구분, 주문수량, 주문가격, 호가유형):"""
            주문번호, 응답메시지 = self.ls.order_stock(종목코드, 주문구분, 주문수량, 주문가격, 주문유형)
            if self._check_order_error(주문번호, 응답메시지, 종목코드, 종목명, 주문구분, 주문가격, 주문수량):
                index = self._get_index()
                if 주문구분 == '매수':
                    self.dict_intg['추정예수금'] -= 주문수량 * 주문가격
                    add_time = self.dict_set['매수취소시간초']
                else:
                    add_time = self.dict_set['매도취소시간초']

                self.dict_order[주문구분][종목코드] = [
                    timedelta_sec(add_time), 정정횟수, 주문가격, 주문수량, get_hogaunit_stock(주문가격)
                ]

                self._update_chegeollist(
                    index, 종목코드, 종목명, f'{주문구분}접수', 주문수량, 0, 주문수량, 0, index[:14], 주문가격, 주문번호
                )

                self.windowQ.put((
                    UI_NUM['기본로그'], f'주문 관리 시스템 알림 - [{주문구분}접수] {종목명} | {주문가격} | {주문수량}'
                ))

        elif 주문구분 in ('매수정정', '매도정정'):
            """def order_modify_stock(self, 종목코드, 원주문번호, 주문수량, 주문가격, 호가유형):"""
            주문유형 = self.dict_set[f'{주문구분[:2]}주문유형']
            주문번호, 응답메시지 = self.ls.order_modify_stock(종목코드, 원주문번호, 주문수량, 주문가격, 주문유형)
            self._check_order_error(주문번호, 응답메시지, 종목코드, 종목명, 주문구분, 주문가격, 주문수량)

        elif 주문구분 in ('매수취소', '매도취소'):
            """def order_cancel_stock(self, 종목코드, 원주문번호, 주문수량):"""
            주문번호, 응답메시지 = self.ls.order_cancel_stock(종목코드, 원주문번호, 주문수량)
            self._check_order_error(주문번호, 응답메시지, 종목코드, 종목명, 주문구분, 주문가격, 주문수량)

        self.order_time = timedelta_sec(0.2)

    @error_decorator
    def _convert_order_data(self, data):
        """주문체결 데이터를 변환합니다."""
        body = data['body']
        if body is None:
            return

        if 'ordxctptncode' not in body:
            return

        체결유형 = body['ordxctptncode']
        if 체결유형 in ('11', '12', '13'):
            매매구분 = body['bnstp']
            주문구분 = LsRestData.국내주식주문체결코드[매매구분]
            체결구분 = LsRestData.국내주식주문체결코드[체결유형]
            종목코드 = body['shtnIsuno'][-6:]
            주문수량 = int(body['ordqty'])
            체결수량 = int(body['execqty'])
            미체결수량 = int(body['unercqty'])
            체결가격 = int(body['execprc'])
            주문가격 = int(body['ordprc'])
            체결시간 = f"{self.str_today}{int(int(body['exectime']) / 1000):06d}"
            주문번호 = int(body['ordno'])
            self._update_chejan_data(
                주문구분, 체결구분, 종목코드, 주문수량, 체결수량, 미체결수량, 체결가격, 주문가격, 체결시간, 주문번호
            )

    def _get_modify_price(self, 현재가, 정정호가, 종목코드):
        """매수 정정 가격을 반환합니다."""
        return int(현재가 - 정정호가)

    def _get_profit(self, 매입금액, 보유금액):
        """수익을 계산합니다."""
        return get_profit_stock(매입금액, 보유금액, self.is_etfn)

    def _get_hogaunit(self, 주문가격또는종목코드):
        """호가 단위를 반환합니다."""
        return get_hogaunit_stock(주문가격또는종목코드)
