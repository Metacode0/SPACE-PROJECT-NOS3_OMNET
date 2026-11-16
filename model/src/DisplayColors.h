#ifndef DTWIN_DISPLAYCOLORS_H
#define DTWIN_DISPLAYCOLORS_H

// Qtenv 노드 글자(display string t)에 쓰는 색. 여러 모듈이 같은 뜻에 같은 색을 쓰도록 한곳에 둔다.

namespace dtwin {

constexpr const char *COLOR_OK = "#1A7F37";        // 정상(초록): 위성이 보임, 안테나 지향 정상
constexpr const char *COLOR_WARNING = "#CF222E";   // 경고(빨강): 안테나 지향 오차가 허용치를 넘음
constexpr const char *COLOR_INACTIVE = "#8C959F";  // 비활성(회색): 위성이 지평선 아래
constexpr const char *COLOR_FIREWALL = "#0550AE";  // 방화벽 집계 글자의 기본색(파랑)

} // namespace dtwin

#endif
