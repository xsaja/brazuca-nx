// The Vulkan side of shadow_gather_test.py: runs its compute shader on the PC's NVIDIA GPU over a 1024 x 1024 map whose texels are
// their own numbers. Next to an edge the two ways round a float differently now and then: at most 1 in 100,000 there.
#include <vulkan/vulkan.h>
#include <cstdio>
#include <cstring>
#include <vector>
#define CK(x) do{VkResult r_=(x); if(r_){std::printf("%s: %d\n",#x,r_);return 1;}}while(0)
static VkPhysicalDevice pd; static VkDevice d;
static uint32_t Mem(uint32_t bits,VkMemoryPropertyFlags f){VkPhysicalDeviceMemoryProperties m;vkGetPhysicalDeviceMemoryProperties(pd,&m);for(uint32_t i=0;i<m.memoryTypeCount;++i)if((bits>>i&1)&&(m.memoryTypes[i].propertyFlags&f)==f)return i;return 0;}
static VkBuffer Buf(VkDeviceSize n,VkBufferUsageFlags u,void**p){VkBufferCreateInfo b{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};b.size=n;b.usage=u;VkBuffer x;vkCreateBuffer(d,&b,0,&x);VkMemoryRequirements r;vkGetBufferMemoryRequirements(d,x,&r);VkMemoryAllocateInfo a{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};a.allocationSize=r.size;a.memoryTypeIndex=Mem(r.memoryTypeBits,VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT);VkDeviceMemory m;vkAllocateMemory(d,&a,0,&m);vkBindBufferMemory(d,x,m,0);vkMapMemory(d,m,0,n,0,p);return x;}
int main(int c,char**v){
  VkApplicationInfo ai{VK_STRUCTURE_TYPE_APPLICATION_INFO};ai.apiVersion=VK_API_VERSION_1_1;VkInstanceCreateInfo ic{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};ic.pApplicationInfo=&ai;VkInstance in;CK(vkCreateInstance(&ic,0,&in));
  uint32_t n=8;VkPhysicalDevice pds[8];vkEnumeratePhysicalDevices(in,&n,pds);VkPhysicalDeviceProperties pp;for(uint32_t i=0;i<n;++i){vkGetPhysicalDeviceProperties(pds[i],&pp);if(pp.vendorID==0x10DE){pd=pds[i];break;}}if(!pd)return 1;std::printf("%s\n",pp.deviceName);
  float pr=1;VkDeviceQueueCreateInfo q{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};q.queueCount=1;q.pQueuePriorities=&pr;VkDeviceCreateInfo dc{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};dc.queueCreateInfoCount=1;dc.pQueueCreateInfos=&q;CK(vkCreateDevice(pd,&dc,0,&d));VkQueue Q;vkGetDeviceQueue(d,0,0,&Q);
  std::vector<char> spv(1<<16);FILE*f=fopen(v[1],"rb");size_t sn=fread(spv.data(),1,spv.size(),f);fclose(f);
  VkShaderModuleCreateInfo sm{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO};sm.codeSize=sn;sm.pCode=(uint32_t*)spv.data();VkShaderModule S;CK(vkCreateShaderModule(d,&sm,0,&S));
  VkDescriptorSetLayoutBinding b[2]={{0,VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER,1,VK_SHADER_STAGE_COMPUTE_BIT},{1,VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,1,VK_SHADER_STAGE_COMPUTE_BIT}};
  VkDescriptorSetLayoutCreateInfo lc{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO};lc.bindingCount=2;lc.pBindings=b;VkDescriptorSetLayout L;vkCreateDescriptorSetLayout(d,&lc,0,&L);
  VkPushConstantRange pc{VK_SHADER_STAGE_COMPUTE_BIT,0,20};VkPipelineLayoutCreateInfo pl{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};pl.setLayoutCount=1;pl.pSetLayouts=&L;pl.pushConstantRangeCount=1;pl.pPushConstantRanges=&pc;VkPipelineLayout PL;vkCreatePipelineLayout(d,&pl,0,&PL);
  VkComputePipelineCreateInfo cp{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};cp.stage={VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,0,0,VK_SHADER_STAGE_COMPUTE_BIT,S,"main"};cp.layout=PL;VkPipeline P;CK(vkCreateComputePipelines(d,0,1,&cp,0,&P));
  VkCommandPoolCreateInfo cpi{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};cpi.flags=2;VkCommandPool CP;vkCreateCommandPool(d,&cpi,0,&CP);VkCommandBufferAllocateInfo ca{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};ca.commandPool=CP;ca.commandBufferCount=1;VkCommandBuffer C;vkAllocateCommandBuffers(d,&ca,&C);
  VkDescriptorPoolSize ps[2]={{VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER,8},{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,8}};VkDescriptorPoolCreateInfo dp{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};dp.maxSets=8;dp.poolSizeCount=2;dp.pPoolSizes=ps;VkDescriptorPool DP;vkCreateDescriptorPool(d,&dp,0,&DP);
  uint32_t*res;VkBuffer RB=Buf(64,VK_BUFFER_USAGE_STORAGE_BUFFER_BIT,(void**)&res);
  const uint32_t sizes[1][2]={{1024,1024}}; bool fail=false;
  for(auto&z:sizes){uint32_t W=z[0],H=z[1];float*px;VkBuffer UB=Buf(W*H*4,VK_BUFFER_USAGE_TRANSFER_SRC_BIT,(void**)&px);for(uint32_t i=0;i<W*H;++i)px[i]=float(i);
    VkImageCreateInfo ii{VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO};ii.imageType=VK_IMAGE_TYPE_2D;ii.format=VK_FORMAT_R32_SFLOAT;ii.extent={W,H,1};ii.mipLevels=ii.arrayLayers=1;ii.samples=VK_SAMPLE_COUNT_1_BIT;ii.usage=VK_IMAGE_USAGE_SAMPLED_BIT|VK_IMAGE_USAGE_TRANSFER_DST_BIT;VkImage I;CK(vkCreateImage(d,&ii,0,&I));VkMemoryRequirements r;vkGetImageMemoryRequirements(d,I,&r);VkMemoryAllocateInfo a{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};a.allocationSize=r.size;a.memoryTypeIndex=Mem(r.memoryTypeBits,VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT);VkDeviceMemory m;CK(vkAllocateMemory(d,&a,0,&m));vkBindImageMemory(d,I,m,0);
    VkImageViewCreateInfo iv{VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO};iv.image=I;iv.viewType=VK_IMAGE_VIEW_TYPE_2D;iv.format=ii.format;iv.subresourceRange={VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1};VkImageView V;vkCreateImageView(d,&iv,0,&V);
    VkSamplerCreateInfo si{VK_STRUCTURE_TYPE_SAMPLER_CREATE_INFO};si.addressModeU=si.addressModeV=si.addressModeW=VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE;VkSampler SA;vkCreateSampler(d,&si,0,&SA);
    VkDescriptorSetAllocateInfo da{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};da.descriptorPool=DP;da.descriptorSetCount=1;da.pSetLayouts=&L;VkDescriptorSet D;CK(vkAllocateDescriptorSets(d,&da,&D));VkDescriptorImageInfo di{SA,V,VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL};VkDescriptorBufferInfo db{RB,0,64};VkWriteDescriptorSet w[2]={{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET,0,D,0,0,1,VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER,&di},{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET,0,D,1,0,1,VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,0,&db}};vkUpdateDescriptorSets(d,2,w,0,0);
    bool first=true;
    for(uint32_t mode=0;mode<3;++mode)for(float bias:{0.0f}){std::memset(res,0,64);
      for(uint32_t k=0;k<8;++k){VkCommandBufferBeginInfo bi{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};vkBeginCommandBuffer(C,&bi);
        if(first){VkImageMemoryBarrier ib{VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER};ib.dstAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;ib.newLayout=VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL;ib.image=I;ib.subresourceRange=iv.subresourceRange;vkCmdPipelineBarrier(C,1,VK_PIPELINE_STAGE_TRANSFER_BIT,0,0,0,0,0,1,&ib);VkBufferImageCopy bc{};bc.imageSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1};bc.imageExtent={W,H,1};vkCmdCopyBufferToImage(C,UB,I,VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL,1,&bc);ib.srcAccessMask=ib.dstAccessMask;ib.dstAccessMask=VK_ACCESS_SHADER_READ_BIT;ib.oldLayout=ib.newLayout;ib.newLayout=VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL;vkCmdPipelineBarrier(C,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,0,0,0,0,0,1,&ib);first=false;}
        struct{uint32_t s,m,w,h;float b;}pu{(k+1)*0x1234567u+mode*77u,mode,W,H,bias};vkCmdBindPipeline(C,VK_PIPELINE_BIND_POINT_COMPUTE,P);vkCmdBindDescriptorSets(C,VK_PIPELINE_BIND_POINT_COMPUTE,PL,0,1,&D,0,0);vkCmdPushConstants(C,PL,VK_SHADER_STAGE_COMPUTE_BIT,0,20,&pu);vkCmdDispatch(C,2048,1,1);
        vkEndCommandBuffer(C);VkSubmitInfo su{VK_STRUCTURE_TYPE_SUBMIT_INFO};su.commandBufferCount=1;su.pCommandBuffers=&C;CK(vkQueueSubmit(Q,1,&su,0));CK(vkQueueWaitIdle(Q));}
      float a0,a1;std::memcpy(&a0,&res[3],4);std::memcpy(&a1,&res[4],4);std::printf("  %s: %u places, %u differ (first at %.5f %.5f)\n",mode==0?"anywhere":mode==1?"next to the texels' edges and centres":"outside too",res[2],res[0],a0,a1); fail|=mode!=1?res[0]!=0:res[0]>res[2]/100000;}
  }
  return fail;
}
