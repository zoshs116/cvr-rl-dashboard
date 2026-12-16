// Isolated std::getline diagnostic. No Unitree, DDS, ROS or robot control code.
#include <iostream>
#include <iomanip>
#include <fstream>
#include <sstream>
#include <string>
#include <unistd.h>
#include <termios.h>

std::string escaped(const std::string& value) {
    std::ostringstream out;
    out << '"';
    for (unsigned char c : value) {
        if (c >= 32 && c <= 126 && c != '\\' && c != '"') out << char(c);
        else out << "\\x" << std::hex << std::setw(2) << std::setfill('0') << unsigned(c);
    }
    out << '"'; return out.str();
}
int main() {
    const std::string expected="TETHERED_GO2";
    std::ostringstream report;
    report << "NO ROBOT CONNECTION OR COMMANDS\n";
    report << "stdin_is_terminal=" << (isatty(STDIN_FILENO)?"yes":"no") << '\n';
    termios attrs{};
    if (tcgetattr(STDIN_FILENO,&attrs)==0) {
        report << "canonical_line_input=" << ((attrs.c_lflag&ICANON)?"yes":"no") << '\n';
        report << "carriage_return_maps_to_newline=" << ((attrs.c_iflag&ICRNL)?"yes":"no") << '\n';
    }
    std::cout << "로봇에 접속하지 않는 입력 검사입니다.\n"
              << "아래 문구만 입력하고 Enter를 누르세요: TETHERED_GO2\n> " << std::flush;
    std::string input;
    const bool read_ok=bool(std::getline(std::cin,input));
    if(input.size()>512)input.resize(512);
    const bool match=read_ok && input==expected;
    report << "read_ok=" << (read_ok?"yes":"no") << '\n'
           << "stdin_eof=" << (std::cin.eof()?"yes":"no") << '\n'
           << "expected=" << expected << '\n'
           << "expected_bytes=" << expected.size() << '\n'
           << "received=" << escaped(input) << '\n'
           << "received_bytes=" << input.size() << '\n'
           << "exact_match=" << (match?"yes":"no") << '\n';
    if(!read_ok)report << "원인: 입력을 읽기 전에 EOF 또는 입력 오류가 발생했습니다.\n";
    else if(match)report << "입력 일치: 같은 std::getline 비교에서 이 문자열은 정상 통과합니다.\n";
    else if(input.empty())report << "원인: 빈 줄이 들어왔습니다.\n";
    else if(input.find("./build/")!=std::string::npos || input.find("pipefail")!=std::string::npos)
        report << "원인: 확인 문구 대신 실행 명령이 입력됐습니다.\n";
    else if(input.find('\033')!=std::string::npos)
        report << "원인: 붙여넣기에 터미널 제어 문자가 섞였습니다.\n";
    else if(input.front()==' ' || input.back()==' ' || input.back()=='\r' || input.front()=='\t' || input.back()=='\t')
        report << "원인: 앞뒤 공백, 탭 또는 CR 문자가 포함됐습니다.\n";
    else report << "원인: 확인 문구와 다른 글자 또는 보이지 않는 문자가 포함됐습니다.\n";
    const auto result=report.str();
    std::ofstream log("/tmp/go2-confirmation-check.log",std::ios::binary|std::ios::trunc);
    log << result;log.close();
    std::cout << '\n' << result << "결과 파일: /tmp/go2-confirmation-check.log\n";
    return match?0:3;
}
