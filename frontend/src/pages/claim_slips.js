        import {workspace} from '../workspace.js';
        import {el} from '../dom.js';

        const page = {
  "title": "掉签旗面的认领",
  "module": "旗面认领单",
  "caption": "旗面认领单",
  "detail": "散场后掉签的旗面先只记折深、折距和平行线数；复核员给定最远距离和领先幅度后与借出旗面的签认旧样比对，过不了门槛或撞旗的留待查。",
  "path": "/claim_slips",
  "columns": [
    {
      "name": "code",
      "label": "认领单号"
    },
    {
      "name": "depth",
      "label": "折深 mm"
    },
    {
      "name": "width",
      "label": "折距 mm"
    },
    {
      "name": "lines",
      "label": "平行线数"
    },
    {
      "name": "status",
      "label": "状态"
    },
    {
      "name": "flag",
      "label": "认领旗面"
    },
    {
      "name": "candidate",
      "label": "比对候选"
    },
    {
      "name": "distance",
      "label": "标准化距离"
    },
    {
      "name": "margin",
      "label": "领先幅度"
    },
    {
      "name": "runner_up",
      "label": "第二名"
    },
    {
      "name": "guide",
      "label": "签收参考号"
    },
    {
      "name": "receipt",
      "label": "归还凭据"
    },
    {
      "name": "reason",
      "label": "待查原因"
    }
  ],
  "layout": "split",
  "view": "table",
  "actions": [
    {
      "name": "record_claim",
      "label": "登记认领单",
      "path": "/claim_slips/record-claim",
      "fields": [
        {
          "name": "code",
          "label": "认领单号",
          "kind": "text",
          "initial": "CLAIM-24"
        },
        {
          "name": "depth",
          "label": "折深 mm",
          "kind": "float",
          "initial": 3.12
        },
        {
          "name": "width",
          "label": "折距 mm",
          "kind": "float",
          "initial": 10.1
        },
        {
          "name": "lines",
          "label": "平行线数",
          "kind": "int",
          "initial": 5
        }
      ],
      "help": "先只记三项读数，旗号暂不落单。",
      "roles": [
        "operator",
        "reviewer"
      ],
      "success": "已写入"
    },
    {
      "name": "resolve_claim",
      "label": "比对认领单",
      "path": "/claim_slips/resolve-claim",
      "fields": [
        {
          "name": "claim",
          "label": "认领单号",
          "kind": "text",
          "initial": "CLAIM-24"
        },
        {
          "name": "max_distance",
          "label": "最远距离",
          "kind": "float",
          "initial": 1.0
        },
        {
          "name": "lead_margin",
          "label": "领先幅度",
          "kind": "float",
          "initial": 0.2
        }
      ],
      "help": "只用签认过的旧样，且只比仍在借出的旗面；撞旗时先办成的得旗。",
      "roles": [
        "reviewer"
      ],
      "success": "已写入"
    },
    {
      "name": "sign_claim",
      "label": "凭旧推荐签收",
      "path": "/claim_slips/sign-claim",
      "fields": [
        {
          "name": "claim",
          "label": "认领单号",
          "kind": "text",
          "initial": "CLAIM-24"
        },
        {
          "name": "guide",
          "label": "参考号",
          "kind": "text",
          "initial": "REFERENCE-0"
        },
        {
          "name": "receipt",
          "label": "归还凭据",
          "kind": "text",
          "initial": "RETURN-24"
        }
      ],
      "help": "同一归还凭据重试不重复签收；待查读数不得改认别的旗面。",
      "roles": [
        "reviewer"
      ],
      "success": "已写入"
    }
  ]
};

        export const {title} = page;
        export const key = "claim_slips";
        export async function render(root, role) {
          await workspace(root, role, page);

        }
