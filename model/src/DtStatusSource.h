#ifndef DTWIN_DTSTATUSSOURCE_H
#define DTWIN_DTSTATUSSOURCE_H

#include <string>

namespace dtwin {

/**
 * 노드 글자(display string t)에 한 줄을 보태는 모듈. 한 노드에 글자를 쓰는 모듈이 둘 이상이면
 * (예: 지상국 = 방화벽 집계 + 안테나 지향) DtFirewallAcl이 이 인터페이스를 가진 형제 모듈의 글자를 이어 붙인다.
 */
class DtStatusSource
{
  public:
    virtual ~DtStatusSource() {}
    virtual std::string statusText() const = 0;
    /** 비어 있지 않으면 노드 글자 색으로 쓴다(경고 등) */
    virtual std::string statusColor() const { return ""; }
};

} // namespace dtwin

#endif
