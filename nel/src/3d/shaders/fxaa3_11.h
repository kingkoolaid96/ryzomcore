//----------------------------------------------------------------------------------
// File:        es3-kepler\FXAA/FXAA3_11.h
// SDK Version: v3.00 
// Email:       gameworks@nvidia.com
// Site:        http://developer.nvidia.com/
//
// Copyright (c) 2014-2015, NVIDIA CORPORATION. All rights reserved.
//
// Redistribution and use in source and binary forms, with or without
// modification, are permitted provided that the following conditions
// are met:
//  * Redistributions of source code must retain the above copyright
//    notice, this list of conditions and the following disclaimer.
//  * Redistributions in binary form must reproduce the above copyright
//    notice, this list of conditions and the following disclaimer in the
//    documentation and/or other materials provided with the distribution.
//  * Neither the name of NVIDIA CORPORATION nor the names of its
//    contributors may be used to endorse or promote products derived
//    from this software without specific prior written permission.
//
// THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS ``AS IS'' AND ANY
// EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
// IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR
// PURPOSE ARE DISCLAIMED.  IN NO EVENT SHALL THE COPYRIGHT OWNER OR
// CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL,
// EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO,
// PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR
// PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY
// OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
// (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
// OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
//
//----------------------------------------------------------------------------------
// Ryzom/NeL adaptations: PC preset 12, green-as-luma, tex2D sampling,
// and the six-argument Cg interface. See fxaa/README.md for derivation.
// NeL - MMORPG Framework <https://wiki.ryzom.dev/>
// Copyright (C) 2014-2020  Jan BOON (Kaetemi) <jan.boon@kaetemi.be>
//
// This program is free software: you can redistribute it and/or modify
// it under the terms of the GNU Affero General Public License as
// published by the Free Software Foundation, either version 3 of the
// License, or (at your option) any later version.
//
// This program is distributed in the hope that it will be useful,
// but WITHOUT ANY WARRANTY; without even the implied warranty of
// MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
// GNU Affero General Public License for more details.
//
// You should have received a copy of the GNU Affero General Public License
// along with this program.  If not, see <http://www.gnu.org/licenses/>.

float FxaaLuma ( float4 rgba ) {
    return rgba . y ;
}
float4 FxaaPixelShader ( float2 pos , sampler2D tex , float2 fxaaQualityRcpFrame , float fxaaQualitySubpix , float fxaaQualityEdgeThreshold , float fxaaQualityEdgeThresholdMin ) {
    float2 posM ;
    posM . x = pos . x ;
    posM . y = pos . y ;
    float4 rgbyM = tex2D ( tex , posM ) ;
    float lumaS = FxaaLuma ( tex2D ( tex , posM + ( float2 ( 0 , 1 ) * fxaaQualityRcpFrame . xy ) ) ) ;
    float lumaE = FxaaLuma ( tex2D ( tex , posM + ( float2 ( 1 , 0 ) * fxaaQualityRcpFrame . xy ) ) ) ;
    float lumaN = FxaaLuma ( tex2D ( tex , posM + ( float2 ( 0 , - 1 ) * fxaaQualityRcpFrame . xy ) ) ) ;
    float lumaW = FxaaLuma ( tex2D ( tex , posM + ( float2 ( - 1 , 0 ) * fxaaQualityRcpFrame . xy ) ) ) ;
    float maxSM = max ( lumaS , rgbyM . y ) ;
    float minSM = min ( lumaS , rgbyM . y ) ;
    float maxESM = max ( lumaE , maxSM ) ;
    float minESM = min ( lumaE , minSM ) ;
    float maxWN = max ( lumaN , lumaW ) ;
    float minWN = min ( lumaN , lumaW ) ;
    float rangeMax = max ( maxWN , maxESM ) ;
    float rangeMin = min ( minWN , minESM ) ;
    float rangeMaxScaled = rangeMax * fxaaQualityEdgeThreshold ;
    float range = rangeMax - rangeMin ;
    float rangeMaxClamped = max ( fxaaQualityEdgeThresholdMin , rangeMaxScaled ) ;
    bool earlyExit = range < rangeMaxClamped ;
    if ( earlyExit ) return rgbyM ;
    float lumaNW = FxaaLuma ( tex2D ( tex , posM + ( float2 ( - 1 , - 1 ) * fxaaQualityRcpFrame . xy ) ) ) ;
    float lumaSE = FxaaLuma ( tex2D ( tex , posM + ( float2 ( 1 , 1 ) * fxaaQualityRcpFrame . xy ) ) ) ;
    float lumaNE = FxaaLuma ( tex2D ( tex , posM + ( float2 ( 1 , - 1 ) * fxaaQualityRcpFrame . xy ) ) ) ;
    float lumaSW = FxaaLuma ( tex2D ( tex , posM + ( float2 ( - 1 , 1 ) * fxaaQualityRcpFrame . xy ) ) ) ;
    float lumaNS = lumaN + lumaS ;
    float lumaWE = lumaW + lumaE ;
    float subpixRcpRange = 1.0 / range ;
    float subpixNSWE = lumaNS + lumaWE ;
    float edgeHorz1 = ( - 2.0 * rgbyM . y ) + lumaNS ;
    float edgeVert1 = ( - 2.0 * rgbyM . y ) + lumaWE ;
    float lumaNESE = lumaNE + lumaSE ;
    float lumaNWNE = lumaNW + lumaNE ;
    float edgeHorz2 = ( - 2.0 * lumaE ) + lumaNESE ;
    float edgeVert2 = ( - 2.0 * lumaN ) + lumaNWNE ;
    float lumaNWSW = lumaNW + lumaSW ;
    float lumaSWSE = lumaSW + lumaSE ;
    float edgeHorz4 = ( abs ( edgeHorz1 ) * 2.0 ) + abs ( edgeHorz2 ) ;
    float edgeVert4 = ( abs ( edgeVert1 ) * 2.0 ) + abs ( edgeVert2 ) ;
    float edgeHorz3 = ( - 2.0 * lumaW ) + lumaNWSW ;
    float edgeVert3 = ( - 2.0 * lumaS ) + lumaSWSE ;
    float edgeHorz = abs ( edgeHorz3 ) + edgeHorz4 ;
    float edgeVert = abs ( edgeVert3 ) + edgeVert4 ;
    float subpixNWSWNESE = lumaNWSW + lumaNESE ;
    float lengthSign = fxaaQualityRcpFrame . x ;
    bool horzSpan = edgeHorz >= edgeVert ;
    float subpixA = subpixNSWE * 2.0 + subpixNWSWNESE ;
    if ( ! horzSpan ) lumaN = lumaW ;
    if ( ! horzSpan ) lumaS = lumaE ;
    if ( horzSpan ) lengthSign = fxaaQualityRcpFrame . y ;
    float subpixB = ( subpixA * ( 1.0 / 12.0 ) ) - rgbyM . y ;
    float gradientN = lumaN - rgbyM . y ;
    float gradientS = lumaS - rgbyM . y ;
    float lumaNN = lumaN + rgbyM . y ;
    float lumaSS = lumaS + rgbyM . y ;
    bool pairN = abs ( gradientN ) >= abs ( gradientS ) ;
    float gradient = max ( abs ( gradientN ) , abs ( gradientS ) ) ;
    if ( pairN ) lengthSign = - lengthSign ;
    float subpixC = saturate ( abs ( subpixB ) * subpixRcpRange ) ;
    float2 posB ;
    posB . x = posM . x ;
    posB . y = posM . y ;
    float2 offNP ;
    offNP . x = ( ! horzSpan ) ? 0.0 : fxaaQualityRcpFrame . x ;
    offNP . y = ( horzSpan ) ? 0.0 : fxaaQualityRcpFrame . y ;
    if ( ! horzSpan ) posB . x += lengthSign * 0.5 ;
    if ( horzSpan ) posB . y += lengthSign * 0.5 ;
    float2 posN ;
    posN . x = posB . x - offNP . x * 1.0 ;
    posN . y = posB . y - offNP . y * 1.0 ;
    float2 posP ;
    posP . x = posB . x + offNP . x * 1.0 ;
    posP . y = posB . y + offNP . y * 1.0 ;
    float subpixD = ( ( - 2.0 ) * subpixC ) + 3.0 ;
    float lumaEndN = FxaaLuma ( tex2D ( tex , posN ) ) ;
    float subpixE = subpixC * subpixC ;
    float lumaEndP = FxaaLuma ( tex2D ( tex , posP ) ) ;
    if ( ! pairN ) lumaNN = lumaSS ;
    float gradientScaled = gradient * 1.0 / 4.0 ;
    float lumaMM = rgbyM . y - lumaNN * 0.5 ;
    float subpixF = subpixD * subpixE ;
    bool lumaMLTZero = lumaMM < 0.0 ;
    lumaEndN -= lumaNN * 0.5 ;
    lumaEndP -= lumaNN * 0.5 ;
    bool doneN = abs ( lumaEndN ) >= gradientScaled ;
    bool doneP = abs ( lumaEndP ) >= gradientScaled ;
    if ( ! doneN ) posN . x -= offNP . x * 1.5 ;
    if ( ! doneN ) posN . y -= offNP . y * 1.5 ;
    bool doneNP = ( ! doneN ) || ( ! doneP ) ;
    if ( ! doneP ) posP . x += offNP . x * 1.5 ;
    if ( ! doneP ) posP . y += offNP . y * 1.5 ;
    if ( doneNP ) {
        if ( ! doneN ) lumaEndN = FxaaLuma ( tex2D ( tex , posN . xy ) ) ;
        if ( ! doneP ) lumaEndP = FxaaLuma ( tex2D ( tex , posP . xy ) ) ;
        if ( ! doneN ) lumaEndN = lumaEndN - lumaNN * 0.5 ;
        if ( ! doneP ) lumaEndP = lumaEndP - lumaNN * 0.5 ;
        doneN = abs ( lumaEndN ) >= gradientScaled ;
        doneP = abs ( lumaEndP ) >= gradientScaled ;
        if ( ! doneN ) posN . x -= offNP . x * 2.0 ;
        if ( ! doneN ) posN . y -= offNP . y * 2.0 ;
        doneNP = ( ! doneN ) || ( ! doneP ) ;
        if ( ! doneP ) posP . x += offNP . x * 2.0 ;
        if ( ! doneP ) posP . y += offNP . y * 2.0 ;
        if ( doneNP ) {
            if ( ! doneN ) lumaEndN = FxaaLuma ( tex2D ( tex , posN . xy ) ) ;
            if ( ! doneP ) lumaEndP = FxaaLuma ( tex2D ( tex , posP . xy ) ) ;
            if ( ! doneN ) lumaEndN = lumaEndN - lumaNN * 0.5 ;
            if ( ! doneP ) lumaEndP = lumaEndP - lumaNN * 0.5 ;
            doneN = abs ( lumaEndN ) >= gradientScaled ;
            doneP = abs ( lumaEndP ) >= gradientScaled ;
            if ( ! doneN ) posN . x -= offNP . x * 4.0 ;
            if ( ! doneN ) posN . y -= offNP . y * 4.0 ;
            doneNP = ( ! doneN ) || ( ! doneP ) ;
            if ( ! doneP ) posP . x += offNP . x * 4.0 ;
            if ( ! doneP ) posP . y += offNP . y * 4.0 ;
            if ( doneNP ) {
                if ( ! doneN ) lumaEndN = FxaaLuma ( tex2D ( tex , posN . xy ) ) ;
                if ( ! doneP ) lumaEndP = FxaaLuma ( tex2D ( tex , posP . xy ) ) ;
                if ( ! doneN ) lumaEndN = lumaEndN - lumaNN * 0.5 ;
                if ( ! doneP ) lumaEndP = lumaEndP - lumaNN * 0.5 ;
                doneN = abs ( lumaEndN ) >= gradientScaled ;
                doneP = abs ( lumaEndP ) >= gradientScaled ;
                if ( ! doneN ) posN . x -= offNP . x * 12.0 ;
                if ( ! doneN ) posN . y -= offNP . y * 12.0 ;
                doneNP = ( ! doneN ) || ( ! doneP ) ;
                if ( ! doneP ) posP . x += offNP . x * 12.0 ;
                if ( ! doneP ) posP . y += offNP . y * 12.0 ;
            }
        }
    }
    float dstN = posM . x - posN . x ;
    float dstP = posP . x - posM . x ;
    if ( ! horzSpan ) dstN = posM . y - posN . y ;
    if ( ! horzSpan ) dstP = posP . y - posM . y ;
    bool goodSpanN = ( lumaEndN < 0.0 ) != lumaMLTZero ;
    float spanLength = ( dstP + dstN ) ;
    bool goodSpanP = ( lumaEndP < 0.0 ) != lumaMLTZero ;
    float spanLengthRcp = 1.0 / spanLength ;
    bool directionN = dstN < dstP ;
    float dst = min ( dstN , dstP ) ;
    bool goodSpan = directionN ? goodSpanN : goodSpanP ;
    float subpixG = subpixF * subpixF ;
    float pixelOffset = ( dst * ( - spanLengthRcp ) ) + 0.5 ;
    float subpixH = subpixG * fxaaQualitySubpix ;
    float pixelOffsetGood = goodSpan ? pixelOffset : 0.0 ;
    float pixelOffsetSubpix = max ( pixelOffsetGood , subpixH ) ;
    if ( ! horzSpan ) posM . x += pixelOffsetSubpix * lengthSign ;
    if ( horzSpan ) posM . y += pixelOffsetSubpix * lengthSign ;
    return float4 ( tex2D ( tex , posM ) . xyz , rgbyM . y ) ;
}
