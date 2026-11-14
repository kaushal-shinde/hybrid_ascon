"""Narrow, checked experiment-local RTL fixes; original cores stay unchanged."""

def elephant(source):
    old='''        S_IT_TAGAD_CHK: if ((it + 8'd1) < nblocks_ad) begin
          perm_state <= tagad_input;
          perm_iv <= 8'h75; perm_rnd <= 7'd0; perm_ret <= S_IT_TAGAD_XOR;
          fsm <= S_PERM_RUN;
        end else fsm <= S_IT_NEXT;'''
    new='''        // Evaluate the AD lookahead at consumption time. A continuous
        // function call with hidden module-memory inputs can retain stale
        // bytes while its explicit iteration argument remains unchanged.
        S_IT_TAGAD_CHK: if ((it + 8'd1) < nblocks_ad) begin
          perm_state <= get_ad_block(it + 8'd1);
          fsm <= S_IT_TAGAD_LD;
        end else fsm <= S_IT_NEXT;
        S_IT_TAGAD_LD: begin
          perm_state <= perm_state ^ next_mask;
          perm_iv <= 8'h75; perm_rnd <= 7'd0; perm_ret <= S_IT_TAGAD_XOR;
          fsm <= S_PERM_RUN;
        end'''
    if source.count(old)!=1:raise ValueError('Elephant patch context changed; review patch before rebuilding')
    return source.replace(old,new)


def photonbeetle(source):
    # pt_len is not known until the message header arrives, after AD absorption.
    old="            state[7:0] <= state[7:0] ^ {c0, 5'b0};"
    if source.count(old)!=1:raise ValueError('PHOTON c0 context changed')
    source=source.replace(old,'            // AD domain constant is deferred until the message length is known.')
    old='''        S_DO_PTHDR: if (do_ready) begin
          if (ad_len == 16'd0 && pt_len == 16'd0) fsm <= S_EMPTY_CONST;'''
    new='''        S_DO_PTHDR: if (do_ready) begin
          if (ad_len != 16'd0) state[7:0] <= state[7:0] ^ {c0, 5'b0};
          if (ad_len == 16'd0 && pt_len == 16'd0) fsm <= S_EMPTY_CONST;'''
    if source.count(old)!=1:raise ValueError('PHOTON header context changed')
    return source.replace(old,new)
