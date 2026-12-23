# RouterOS v7 modern. Set pushToken before import.
# Import once. Scheduler starts disabled.
/system script add name=candi-update-pppoe policy=read,test source={
    :local baseUrl "http://202.169.231.242:8082"
    :local srcAddress ""
    :local pushToken "GANTI_TOKEN"
    :if ($pushToken = "GANTI_TOKEN") do={ :error "Set token Candi" }
    :if ([/system script job print count-only where script="candi-update-pppoe"] > 1) do={ :error "Upload masih berjalan" }
    :if ([/system resource get cpu-load] >= 75) do={ :error "CPU tinggi, lewati siklus Candi" }
    :local scanned 0
    :local stamp ([:tonsec [:timestamp]] / 1000000000)
    :local rid [/system identity get name]
    :local accounts [:toarray ""]
    :local ids [/ppp active find where service=pppoe]
    :if ([:len $ids] = 0) do={
        :delay 3s
        :set ids [/ppp active find where service=pppoe]
    }
    :foreach aid in=$ids do={
        :set scanned ($scanned + 1)
        :if (($scanned % 20) = 0) do={
            :delay 100ms
            :if ([/system resource get cpu-load] >= 75) do={ :error "CPU tinggi, hentikan siklus Candi" }
        }
        :local uname [:tostr [/ppp active get $aid name]]
        :local addr [:tostr [/ppp active get $aid address]]
        :local caller [:tostr [/ppp active get $aid caller-id]]
        :local dur [:tostr [/ppp active get $aid uptime]]
        :if ([:len $addr] = 0) do={ :error "IP kosong" }
        :set ($accounts->("u".$uname)) {"user"=$uname;"status"="ONLINE";"ip"=$addr;"mac"=$caller;"uptime"=$dur}
    }
    :local hdr ("Content-Type:application/json,X-Candi-Token:".$pushToken)
    :local cnt [:len $accounts]
    :local meta {"kind"="active";"router_key"="candipetak";"router_identity"=$rid;"epoch"=$stamp;"total"=$cnt;"offset"=0}
    :local batch ""
    :local numRows 0
    :local sent 0
    :foreach idx,item in=$accounts do={
        :if ($numRows > 0) do={ :set batch ($batch.",") }
        :set batch ($batch.[:serialize to=json value=$item options=json.no-string-conversion])
        :set numRows ($numRows + 1)
        :if (($numRows >= 40) or (($sent + $numRows) = $cnt)) do={
            :local jsonPrefix [:serialize to=json value=$meta options=json.no-string-conversion]
            :local body ([:pick $jsonPrefix 0 ([:len $jsonPrefix] - 1)].",\"pppoe\":[".$batch."]}")
            :local reply
            :if ([:len $srcAddress] > 0) do={
                :set reply [/tool fetch src-address=$srcAddress url=($baseUrl."/api/update-pppoe") http-method=post http-header-field=$hdr http-data=$body http-max-redirect-count=0 output=user as-value]
            } else={
                :set reply [/tool fetch url=($baseUrl."/api/update-pppoe") http-method=post http-header-field=$hdr http-data=$body http-max-redirect-count=0 output=user as-value]
            }
            :local ack [:deserialize from=json value=($reply->"data")]
            :if (($ack->"status") != "staged") do={ :error "Bagian ditolak" }
            :delay 150ms
            :set sent ($sent + $numRows)
            :set ($meta->"offset") $sent
            :set batch ""
            :set numRows 0
        }
    }
    :if ($sent != $cnt) do={ :error "Upload tidak lengkap" }
    :set ($meta->"snapshot_complete") true
    :local body [:serialize to=json value=$meta options=json.no-string-conversion]
    :local reply
    :if ([:len $srcAddress] > 0) do={
        :set reply [/tool fetch src-address=$srcAddress url=($baseUrl."/api/update-pppoe") http-method=post http-header-field=$hdr http-data=$body http-max-redirect-count=0 output=user as-value]
    } else={
        :set reply [/tool fetch url=($baseUrl."/api/update-pppoe") http-method=post http-header-field=$hdr http-data=$body http-max-redirect-count=0 output=user as-value]
    }
    :local ack [:deserialize from=json value=($reply->"data")]
    :if (($ack->"status") != "success") do={ :error "Snapshot ditolak" }
    :if ((($ack->"report")->"conflicts") > 0) do={ :log warning "Candi push: konflik username" }
}
/system scheduler add name=candi-update-pppoe interval=1m start-time=startup disabled=yes policy=read,test on-event="/system script run candi-update-pppoe"
