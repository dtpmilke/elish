float4 VSMain(uint id : SV_VertexID) : SV_Position
{
    const float2 positions[3] = {
        float2(0.0, 0.75),
        float2(0.75, -0.75),
        float2(-0.75, -0.75)
    };
    return float4(positions[id], 0.0, 1.0);
}

float4 PSMain() : SV_Target
{
    return float4(1.0, 0.0, 0.0, 1.0);
}
