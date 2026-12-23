`timescale 1ns/1ps
// Independent instruction-level checker for the group 1 program, not a synthesis top.
module tb_group1;
  reg cpu_clk=0, cpu_rst_n=0;
  always #10 cpu_clk = ~cpu_clk;
  reg [31:0] rom[0:30], rf[0:31], ram[0:1];
  reg [31:0] pc=32'h80000000, target=0;
  reg pending=0;
  wire [31:0] inst=rom[pc[6:2]];
  wire [5:0] op=inst[31:26], fn=inst[5:0];
  wire [4:0] rs=inst[25:21], rt=inst[20:16], rd=inst[15:11];
  wire [31:0] a=rf[rs], b=rf[rt], sx={{16{inst[15]}},inst[15:0]};
  wire [31:0] addr=a+sx, mem0=ram[0], ra=rf[31], s3=rf[19], t2=rf[10];
  wire [7:0] byte_val=ram[addr[2]][8*addr[1:0]+:8];
  wire [31:0] debug_wb_pc=pc;
  reg debug_wb_rf_wen, store, byte_op, taken, illegal;
  reg [31:0] debug_wb_rf_wdata, branch_addr;
  reg [4:0] debug_wb_rf_wnum;
  wire [31:0] next_pc=pending ? target : pc+4;
  wire halt=inst==32'h4a000000;
  integer trace_fd, r, i, steps=0, writes=0;
  reg [31:0] ref_pc, ref_data;
  reg [31:0] ref_reg;  // Check the whole field before narrowing to 5 bits.
  reg mismatch=0, passed=0;
  initial begin
    $readmemh("program.hex",rom);
    $readmemh("data.hex",ram);
    for(i=0;i<32;i=i+1) rf[i]=0;
    trace_fd=$fopen("golden_trace.txt","r");
    if (!trace_fd) $fatal(1,"missing TEMU trace");
    #40 cpu_rst_n=1;
    #900 $fatal(1,"timeout");
  end
  always @* begin
    debug_wb_rf_wnum=rt;
    debug_wb_rf_wdata=0;
    store=0; byte_op=0; taken=0; illegal=0;
    branch_addr=pc+4+(sx<<2);
    case(op)
      0: begin
        debug_wb_rf_wnum=rd;
        case(fn)
          0: debug_wb_rf_wdata=b<<inst[10:6];
          6: debug_wb_rf_wdata=b>>a[4:0];
          9: begin taken=1; branch_addr=a; debug_wb_rf_wdata=pc+8; end
          32,33: debug_wb_rf_wdata=a+b;
          37: debug_wb_rf_wdata=a|b;
          38: debug_wb_rf_wdata=a^b;
          default: illegal=1;
        endcase
      end
      4,5: begin taken=(op==4)?(a==b):(a!=b); debug_wb_rf_wnum=0; end
      9: debug_wb_rf_wdata=a+sx;
      12: debug_wb_rf_wdata=a&{16'b0,inst[15:0]};
      13: debug_wb_rf_wdata=a|{16'b0,inst[15:0]};
      15: debug_wb_rf_wdata={inst[15:0],16'b0};
      32: debug_wb_rf_wdata={{24{byte_val[7]}},byte_val};
      35: debug_wb_rf_wdata=ram[addr[2]];
      40,43: begin store=1; byte_op=(op==40); debug_wb_rf_wnum=0; end
      default: begin illegal=!halt; debug_wb_rf_wnum=0; end
    endcase
    debug_wb_rf_wen=cpu_rst_n && !illegal && (debug_wb_rf_wnum!=0);
  end
  always @(posedge cpu_clk) if(cpu_rst_n && !passed) begin
    if(halt) begin
      r=$fscanf(trace_fd,"%h %h %h",ref_pc,ref_reg,ref_data);
      if(r>=0 || pc!==32'h80000068 || ram[1]!==32'h12345678 || steps!=27 || writes!=18 || rf[2]!==1 || rf[21]!==255 ||
         mem0!==32'hff80 || ra!==32'h80000064 || s3!==32'h0fffffff)
        $fatal(1,"final state or trace length mismatch");
      $fclose(trace_fd);
      passed<=1;
      $display("GROUP1_PASS steps=%0d writes=%0d mem0=%h ra=%h s3=%h",steps,writes,mem0,ra,s3);
      #30 $finish;
    end else begin
      if(illegal || pc[31:7]!=25'h1000000 || pc[1:0]!=0) $fatal(1,"unexpected PC/op");
      if((store || op==32 || op==35) && addr[31:3]!=29'h10002000) $fatal(1,"address");
      if(store && byte_op) ram[addr[2]][8*addr[1:0]+:8]<=b[7:0];
      else if(store) ram[addr[2]]<=b;
      if(debug_wb_rf_wen) begin
        r=$fscanf(trace_fd,"%h %h %h",ref_pc,ref_reg,ref_data);
        if(r!=3 || ref_pc!==pc || ref_reg!=={27'b0,debug_wb_rf_wnum} || ref_data!==debug_wb_rf_wdata) begin
          mismatch=1;
          $fatal(1,"TRACE_MISMATCH index=%0d pc=%h time_ns=%0d",writes,pc,$time);
        end
        $display("%0t %08h %02h %08h",$time,pc,debug_wb_rf_wnum,debug_wb_rf_wdata);
        rf[debug_wb_rf_wnum]<=debug_wb_rf_wdata;
        writes<=writes+1;
      end
      pending<=taken;
      if(taken) target<=branch_addr;
      pc<=next_pc;
      steps<=steps+1;
    end
  end
endmodule
